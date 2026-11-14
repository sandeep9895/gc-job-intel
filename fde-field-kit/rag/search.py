"""Find the help-article sections closest in meaning to a question.

Run from the fde-field-kit folder:  python rag\\search.py "how do I hide candidate names?"
"""
import sys

from google.genai import types

from common import DIMENSIONS, EMBED_MODEL, client, connect, to_vector


def search(question, k=3):
    ai = client()  # keep a reference so the HTTP client stays open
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
            "SELECT article, section, 1 - (embedding <=> CAST(%s AS vector)) AS similarity "
            "FROM help_chunks ORDER BY embedding <=> CAST(%s AS vector) LIMIT %s",
            (qvec, qvec, k),
        )
        return cur.fetchall()
    finally:
        conn.close()

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "How do I hide candidate names?"
    print(f"Q: {question}\n")
    for article, section, sim in search(question):
        print(f"  {sim:.3f}  {article}  >  {section}")
