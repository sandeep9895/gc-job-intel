"""Publish test messages for the Beam pipeline. Event time travels in the `event_ts` attribute.

  python publish_test.py ontime     # 12 messages, event time = now
  python publish_test.py late       # 6 messages, event time in the window that just closed (inside 2 min allowed lateness)
  python publish_test.py toolate    # 4 messages, event time 20 min ago (past allowed lateness -> dead letter)
  python publish_test.py malformed  # 3 bad payloads (bad JSON, missing company_name, not an object)
Run `late` within ~90 seconds after a 5-minute boundary (:00, :05, :10 ...), or it is too late.
"""
import json, sys, time
from google.cloud import pubsub_v1

PROJECT, TOPIC = "gc-job-intel", "new-postings"
COMPANIES = ["Get Connected AI", "KeyBank", "Acme Data"]
pub = pubsub_v1.PublisherClient()
topic = pub.topic_path(PROJECT, TOPIC)


def send(payload, event_ts):
    data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    pub.publish(topic, data, event_ts=str(event_ts)).result()


mode = sys.argv[1]
now = time.time()
if mode == "ontime":
    for i in range(12):
        send({"job_id": 9000 + i, "company_name": COMPANIES[i % 3], "title": "sim"}, now)
elif mode == "late":
    prev_window_start = (int(now) // 300 - 1) * 300
    for i in range(6):
        send({"job_id": 9100 + i, "company_name": COMPANIES[i % 3], "title": "sim"}, prev_window_start + 30 + i)
elif mode == "toolate":
    for i in range(4):
        send({"job_id": 9200 + i, "company_name": COMPANIES[i % 3], "title": "sim"}, now - 1200)
elif mode == "malformed":
    send(b"{not json", now)
    send({"job_id": 9300, "title": "no company"}, now)
    send(b'["a list, not an object"]', now)
else:
    sys.exit(__doc__)
print("published", mode)
