"""Chunk the help articles, embed them with Vertex AI and load them into pgvector.

Safe to re-run: it clears the table and reloads everything.
Run from the fde-field-kit folder:  python rag\\ingest.py
"""
import pathlib
import re

from google.genai import types

from common import DIMENSIONS, EMBED_MODEL, client, connect, to_vector

CORPUS = pathlib.Path(__file__).resolve().parent.parent / "corpus"


def chunk_article(path):
    """One chunk per section. Articles are short, so a section is a natural unit.
    Each chunk is prefixed with its article title so it still makes sense on its own."""
    text = path.read_text(encoding="utf-8").strip()
    title = text.splitlines()[0].lstrip("#").strip()
    parts = re.split(r"\n(?=## )", text)
    for i, part in enumerate(parts):
        part = part.strip()
        section = "Overview" if i == 0 else part.splitlines()[0].lstrip("#").strip()
        yield {
            "article": path.name,
            "title": title,
            "section": section,
            "content": f"{title} - {section}\n\n{part}",
        }


def main():
    chunks = [c for p in sorted(CORPUS.glob("*.md")) for c in chunk_article(p)]
    print(f"{len(chunks)} chunks from {len(list(CORPUS.glob('*.md')))} articles")

    ai = client()
    vectors = []
    for start in range(0, len(chunks), 20):
        batch = chunks[start:start + 20]
        resp = ai.models.embed_content(
            model=EMBED_MODEL,
            contents=[c["content"] for c in batch],
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_DOCUMENT", output_dimensionality=DIMENSIONS
            ),
        )
        vectors += [e.values for e in resp.embeddings]
        print(f"  embedded {len(vectors)}/{len(chunks)}")

    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS help_chunks (
                id        serial PRIMARY KEY,
                article   text NOT NULL,
                title     text NOT NULL,
                section   text NOT NULL,
                content   text NOT NULL,
                embedding vector({DIMENSIONS}) NOT NULL
            )""")
        cur.execute("TRUNCATE help_chunks RESTART IDENTITY")
        cur.executemany(
            "INSERT INTO help_chunks (article, title, section, content, embedding) "
            "VALUES (%s, %s, %s, %s, CAST(%s AS vector))",
            [(c["article"], c["title"], c["section"], c["content"], to_vector(v))
             for c, v in zip(chunks, vectors)],
        )
        conn.commit()
    finally:
        conn.close()
    print(f"Loaded {len(chunks)} chunks into help_chunks")


if __name__ == "__main__":
    main()
