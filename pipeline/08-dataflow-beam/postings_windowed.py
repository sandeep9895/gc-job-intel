"""Streaming Beam pipeline: per-company posting counts in 5-minute fixed windows.

Pub/Sub (event time from the `event_ts` attribute) -> parse/validate -> window -> count per company -> BigQuery.
Malformed or too-late records go to a dead-letter table instead of being dropped.
"""
import argparse
import datetime
import json
import time

import apache_beam as beam
from apache_beam import window
from apache_beam.options.pipeline_options import PipelineOptions, StandardOptions
from apache_beam.transforms import trigger
from apache_beam.utils.windowed_value import PaneInfoTiming

WINDOW_SECONDS = 300
ALLOWED_LATENESS_SECONDS = 120
REQUIRED = ("job_id", "company_name")


def _iso(ts):
    return datetime.datetime.fromtimestamp(float(ts), datetime.timezone.utc).isoformat()


class ParseAndRoute(beam.DoFn):
    """Valid -> main output (timestamped). Malformed or too late -> 'dead' output.

    `too late` = event time is older than the current window grid allows:
    event_time + WINDOW + ALLOWED_LATENESS < now. Beam silently discards data past
    allowed lateness at the grouping step, so it is caught here first and kept.
    The processing-time clock stands in for the watermark, which Beam's Python SDK
    does not expose to a DoFn. On a live stream the two are close.
    """
    DEAD = "dead"

    def __init__(self, now_fn=time.time, allowed_lateness=ALLOWED_LATENESS_SECONDS):
        self.now_fn = now_fn
        self.allowed_lateness = allowed_lateness

    def process(self, msg):
        # msg: (payload bytes, event_ts float seconds) from the source
        payload, event_ts = msg
        raw = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else str(payload)
        try:
            rec = json.loads(raw)
            if not isinstance(rec, dict):
                raise ValueError("payload is not a JSON object")
            missing = [k for k in REQUIRED if rec.get(k) in (None, "")]
            if missing:
                raise ValueError("missing " + ",".join(missing))
        except Exception as e:  # noqa: BLE001
            yield beam.pvalue.TaggedOutput(self.DEAD, {
                "raw_payload": raw[:10000], "reason": "malformed: " + str(e)[:200],
                "event_ts": _iso(event_ts), "dead_lettered_at": _iso(self.now_fn())})
            return
        # lateness is measured against the end of the record's own window
        window_end = (int(event_ts) // WINDOW_SECONDS + 1) * WINDOW_SECONDS
        if self.now_fn() > window_end + self.allowed_lateness:
            yield beam.pvalue.TaggedOutput(self.DEAD, {
                "raw_payload": raw[:10000],
                "reason": "too_late: window closed %ds ago" % int(self.now_fn() - window_end - self.allowed_lateness),
                "event_ts": _iso(event_ts), "dead_lettered_at": _iso(self.now_fn())})
            return
        yield window.TimestampedValue(
            {"job_id": int(rec["job_id"]), "company_name": str(rec["company_name"]), "event_ts": _iso(event_ts)},
            event_ts)


class FormatCount(beam.DoFn):
    def process(self, kv, w=beam.DoFn.WindowParam, pane=beam.DoFn.PaneInfoParam):
        company, n = kv
        yield {"company_name": company, "window_start": _iso(w.start), "window_end": _iso(w.end),
               "posting_count": n, "pane_timing": PaneInfoTiming.to_string(pane.timing),
               "pane_index": pane.index, "written_at": _iso(time.time())}


def windowed_counts(events, allowed_lateness=ALLOWED_LATENESS_SECONDS):
    return (events
            | "Window" >> beam.WindowInto(
                window.FixedWindows(WINDOW_SECONDS),
                trigger=trigger.AfterWatermark(late=trigger.AfterCount(1)),
                accumulation_mode=trigger.AccumulationMode.ACCUMULATING,
                allowed_lateness=allowed_lateness)
            | "KeyByCompany" >> beam.Map(lambda e: e["company_name"])
            | "CountPerCompany" >> beam.combiners.Count.PerElement()
            | "Format" >> beam.ParDo(FormatCount()))


def run(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--subscription", required=True)
    ap.add_argument("--dataset", default="gc-job-intel:jobs_raw")
    ap.add_argument("--allowed_lateness", type=int, default=ALLOWED_LATENESS_SECONDS,
                    help="seconds; plan default is 120, used for both Beam and the too-late check")
    ap.add_argument("--table_suffix", default="", help="e.g. _run2, keeps a test run separate")
    args, beam_args = ap.parse_known_args(argv)
    opts = PipelineOptions(beam_args, save_main_session=True)
    opts.view_as(StandardOptions).streaming = True

    with beam.Pipeline(options=opts) as p:
        msgs = (p
                | "Read" >> beam.io.ReadFromPubSub(subscription=args.subscription, with_attributes=True,
                                                   timestamp_attribute="event_ts")
                | "ToTuple" >> beam.Map(lambda m: (m.data, m.attributes.get("event_ts") and float(m.attributes["event_ts"]) or time.time())))
        routed = msgs | "Route" >> beam.ParDo(ParseAndRoute(allowed_lateness=args.allowed_lateness)).with_outputs(ParseAndRoute.DEAD, main="valid")

        (routed.valid | "ValidRows" >> beam.Map(lambda e: e)
         | "WriteValid" >> beam.io.WriteToBigQuery(
             f"{args.dataset}.beam_events_valid{args.table_suffix}", schema="job_id:INTEGER,company_name:STRING,event_ts:TIMESTAMP",
             write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND,
             create_disposition=beam.io.BigQueryDisposition.CREATE_IF_NEEDED))
        (windowed_counts(routed.valid, args.allowed_lateness)
         | "WriteCounts" >> beam.io.WriteToBigQuery(
             f"{args.dataset}.beam_windowed_counts{args.table_suffix}",
             schema="company_name:STRING,window_start:TIMESTAMP,window_end:TIMESTAMP,posting_count:INTEGER,"
                    "pane_timing:STRING,pane_index:INTEGER,written_at:TIMESTAMP",
             write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND,
             create_disposition=beam.io.BigQueryDisposition.CREATE_IF_NEEDED))
        (routed[ParseAndRoute.DEAD]
         | "WriteDead" >> beam.io.WriteToBigQuery(
             f"{args.dataset}.beam_dead_letter{args.table_suffix}",
             schema="raw_payload:STRING,reason:STRING,event_ts:TIMESTAMP,dead_lettered_at:TIMESTAMP",
             write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND,
             create_disposition=beam.io.BigQueryDisposition.CREATE_IF_NEEDED))


if __name__ == "__main__":
    run()
