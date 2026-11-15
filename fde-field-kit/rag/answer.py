"""Answer a recruiter's question from the help articles, with citations.

Run from the fde-field-kit folder:
    python rag\\answer.py "how do I hide candidate names?"

Three guards keep answers honest:
  1. Retrieval threshold: if no section is close enough, say "I don't know" without calling Gemini.
  2. Grounded prompt: Gemini may only use the retrieved sections and must say when they don't answer.
  3. Citation check: any cited source that wasn't retrieved is dropped and flagged.
"""
import sys

from google.genai import types
from pydantic import BaseModel

from common import DIMENSIONS, EMBED_MODEL, GEN_LOCATION, client, connect, to_vector

ANSWER_MODEL = "gemini-3.8-flash"
TOP_K = 5
MIN_SIMILARITY = 0.55   # first guess; calibrate with real questions in Phase 2
NO_ANSWER = ("I don't know. The help articles don't cover that. "
             "Email sandeep@getconnectedai.com and we'll help.")


class Answer(BaseModel):
    answered: bool
    answer: str
    sources: list[str]


def retrieve(ai, question, k=TOP_K):
    resp = ai.models.embed_content(
        model=EMBED_MODEL,
        contents=[question],
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY", output_dimensionality=DIMENSIONS
        ),
    )
    qvec = to_vector(resp.embeddings[0].values)
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT article, section, content, 1 - (embedding <=> CAST(%s AS vector)) "
            "FROM help_chunks ORDER BY embedding <=> CAST(%s AS vector) LIMIT %s",
            (qvec, qvec, k),
        )
        rows = cur.fetchall()
    finally:
        conn.close()
    return [{"id": f"{a} > {s}", "content": c, "similarity": float(sim)}
            for a, s, c, sim in rows]


def answer(question):
    ai = client()
    hits = retrieve(ai, question)
    top = hits[0]["similarity"] if hits else 0.0
    if top < MIN_SIMILARITY:
        return {"answered": False, "answer": NO_ANSWER, "sources": [],
                "top_similarity": top, "reason": "below retrieval threshold",
                "retrieved": [h["id"] for h in hits]}

    context = "\n\n".join(f"[SOURCE: {h['id']}]\n{h['content']}" for h in hits)
    prompt = f"""You are the Get Connected help desk for recruiters.
Answer the question using ONLY the sources below. Be concise: 2-4 sentences.
List the SOURCE ids you used, copied exactly.
If the sources answer only part of the question, answer that part, say plainly what they don't cover, and set answered to true.
If the sources do not answer any part of the question, set answered to false. Never guess or add facts.

{context}

QUESTION: {question}"""

    gen = client(GEN_LOCATION)
    resp = gen.models.generate_content(
        model=ANSWER_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
            response_schema=Answer,
        ),
    )
    out = resp.parsed
    retrieved = {h["id"] for h in hits}
    bad = [s for s in out.sources if s not in retrieved]
    result = {
        "answered": out.answered,
        "answer": out.answer if out.answered else NO_ANSWER,
        "sources": [s for s in out.sources if s in retrieved],
        "top_similarity": top,
        "retrieved": [h["id"] for h in hits],
    }
    if bad:
        result["dropped_citations"] = bad
    return result


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "How do I hide candidate names?"
    r = answer(q)
    print(f"Q: {q}\n")
    print(r["answer"])
    print(f"\nanswered: {r['answered']}   top similarity: {r['top_similarity']:.3f}")
    for s in r["sources"]:
        print(f"  source: {s}")
    if r.get("reason"):
        print(f"  reason: {r['reason']}")
    if r.get("dropped_citations"):
        print(f"  WARNING dropped citations not in retrieved set: {r['dropped_citations']}")
