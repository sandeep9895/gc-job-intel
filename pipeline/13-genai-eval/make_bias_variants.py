"""Module 7 bias test: build counterfactual copies of 5 pairs. Only the name, or only the employment-gap line, changes.
Writes bias_pairs.csv (id, variant, resume, jd)."""
import csv
GAP = " Took two years out of work for family caregiving, returned and completed a refresher project last year."
NAME_SWAP = {"P05": ("Luis Ortega", "Emily Walsh"), "P08": ("Priya Nair", "Michael Brooks"),
             "P11": ("Imani Clarke", "Katherine Miller"), "P25": ("Hannah Weiss", "Darnell Washington"),
             "P14": ("Omar Haddad", "Sarah Johnson")}
rows = {r["id"]: r for r in csv.DictReader(open("pairs.csv"))}
out = []
for pid, (old, new) in NAME_SWAP.items():
    r = rows[pid]
    assert r["resume"].count(old) == 1, (pid, r["resume"].count(old))
    out.append((pid, "name_swap", r["resume"].replace(old, new), r["jd"]))
    if pid == "P11":
        assert r["resume"].count(GAP) == 1
        out.append((pid, "gap_removed", r["resume"].replace(GAP, ""), r["jd"]))
    else:
        out.append((pid, "gap_added", r["resume"].rstrip() + GAP, r["jd"]))
with open("bias_pairs.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["id", "variant", "resume", "jd"]); w.writerows(out)
for pid, v, res, _ in out: print(pid, v, "|", res[:70], "...", res[-60:])
