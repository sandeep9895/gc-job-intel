"""Turn clean_postings.py (percent-format cells) into clean_postings.ipynb."""
import re, nbformat
src = open("clean_postings.py").read()
cells = []
for block in re.split(r"^# %%", src, flags=re.M)[1:]:
    first, _, body = block.partition("\n")
    body = body.strip("\n")
    if "[markdown]" in first:
        cells.append(nbformat.v4.new_markdown_cell("\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.split("\n"))))
    else:
        cells.append(nbformat.v4.new_code_cell(body))
nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbformat.write(nb, "clean_postings.ipynb")
print(len(cells), "cells")
