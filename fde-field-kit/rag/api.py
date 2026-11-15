"""Thin API and admin view for the recruiter help desk.

Run from the fde-field-kit folder:
    uvicorn api:app --app-dir rag --port 8000
Then open:
    http://127.0.0.1:8000/docs    try POST /ask in the browser
    http://127.0.0.1:8000/admin   which articles answer which questions

Every question is logged to the ask_log table: the start of an audit trail.
"""
import html

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from answer import answer
from common import connect

app = FastAPI(title="Get Connected help desk")


def _init_log():
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ask_log (
                id             serial PRIMARY KEY,
                asked_at       timestamptz NOT NULL DEFAULT now(),
                question       text NOT NULL,
                answered       boolean NOT NULL,
                top_similarity real NOT NULL,
                sources        text NOT NULL,
                answer         text NOT NULL
            )""")
        conn.commit()
    finally:
        conn.close()


_init_log()


class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(body: Question):
    r = answer(body.question)
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO ask_log (question, answered, top_similarity, sources, answer) "
            "VALUES (%s, %s, %s, %s, %s)",
            (body.question, r["answered"], r["top_similarity"], " | ".join(r["sources"]), r["answer"]),
        )
        conn.commit()
    finally:
        conn.close()
    return r


@app.get("/admin", response_class=HTMLResponse)
def admin():
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT article, count(*) FROM help_chunks GROUP BY article ORDER BY article")
        articles = cur.fetchall()
        cur.execute(
            "SELECT asked_at, question, answered, top_similarity, sources "
            "FROM ask_log ORDER BY id DESC LIMIT 50")
        log = cur.fetchall()
        cur.execute("SELECT count(*), count(*) FILTER (WHERE answered) FROM ask_log")
        total, answered = cur.fetchone()
    finally:
        conn.close()

    e = html.escape
    art_rows = "".join(f"<tr><td>{e(a)}</td><td>{n}</td></tr>" for a, n in articles)
    log_rows = "".join(
        f"<tr><td>{t:%Y-%m-%d %H:%M}</td><td>{e(q)}</td>"
        f"<td class='{'yes' if ok else 'no'}'>{'answered' if ok else 'I don&#39;t know'}</td>"
        f"<td>{s:.3f}</td><td>{e(src) or '&mdash;'}</td></tr>"
        for t, q, ok, s, src in log
    )
    rate = f"{answered}/{total} answered" if total else "no questions yet"
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Help desk admin</title>
<style>
body{{font-family:system-ui,sans-serif;margin:24px;color:#0B1526}}
table{{border-collapse:collapse;margin-bottom:28px;width:100%}}
td,th{{border:1px solid #d9dee5;padding:6px 8px;text-align:left;font-size:14px;vertical-align:top}}
th{{background:#eef3f7}} .yes{{color:#1f7a5a}} .no{{color:#b54708}}
</style></head><body>
<h1>Help desk admin</h1>
<h2>Recent questions ({rate})</h2>
<table><tr><th>Asked</th><th>Question</th><th>Result</th><th>Top similarity</th><th>Sources</th></tr>
{log_rows or '<tr><td colspan=5>Ask something at /docs first.</td></tr>'}</table>
<h2>Corpus</h2>
<table><tr><th>Article</th><th>Chunks</th></tr>{art_rows}</table>
</body></html>"""
