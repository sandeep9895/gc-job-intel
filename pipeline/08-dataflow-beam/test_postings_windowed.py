import json
import apache_beam as beam
from apache_beam.testing.test_pipeline import TestPipeline
from apache_beam.testing.util import assert_that, equal_to
from apache_beam.testing.test_stream import TestStream
from apache_beam.options.pipeline_options import StandardOptions
from postings_windowed import ParseAndRoute, windowed_counts, WINDOW_SECONDS, ALLOWED_LATENESS_SECONDS

NOW = 10_000 * WINDOW_SECONDS + 10  # fixed fake clock, 10s into a window
def msg(job, co): return json.dumps({"job_id": job, "company_name": co}).encode()

def route(items):
    with TestPipeline() as p:
        r = (p | beam.Create(items) | beam.ParDo(ParseAndRoute(now_fn=lambda: NOW)).with_outputs("dead", main="valid"))
        assert_that(r.valid | "v" >> beam.Map(lambda e: (e["job_id"], e["company_name"])), equal_to([(1, "A")]), label="valid")
        assert_that(r.dead | "d" >> beam.Map(lambda d: d["reason"].split(":")[0]), equal_to(["malformed", "malformed", "too_late"]), label="dead")

def test_routing():
    ok = (msg(1, "A"), NOW - 5)
    late = (msg(2, "A"), NOW - WINDOW_SECONDS - ALLOWED_LATENESS_SECONDS - 60)
    bad_json = (b"{not json", NOW)
    missing = (json.dumps({"job_id": 3}).encode(), NOW)
    route([ok, late, bad_json, missing])

class _Windowed(beam.PTransform):
    def expand(self, pc):
        return windowed_counts(pc)


def test_windowing_late_pane():
    # window [0,300): two on-time elements for A; once the watermark passes 300 the window fires ON_TIME (2);
    # a late element still inside the 120s allowed lateness fires a LATE pane with the updated count (3).
    ts = (TestStream().advance_watermark_to(0)
          .add_elements([{"company_name": "A"}], event_timestamp=10)
          .add_elements([{"company_name": "A"}], event_timestamp=20)
          .advance_watermark_to(301)
          .add_elements([{"company_name": "A"}], event_timestamp=30)
          .advance_watermark_to(10_000).advance_watermark_to_infinity())
    with TestPipeline() as p:
        p.options.view_as(StandardOptions).streaming = True
        res = p | ts | _Windowed()
        assert_that(res | beam.Map(lambda r: (r["pane_timing"], r["posting_count"])),
                    equal_to([("ON_TIME", 2), ("LATE", 3)]))
