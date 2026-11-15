"""Scores the resume agent against the golden sets. Writes agent_eval_results.json and agent_eval_summary.json."""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pipeline import extract, redact, screen

HERE = os.path.dirname(__file__)
G = os.path.join(HERE, "golden")
resumes = {r["id"]: r for r in json.load(open(os.path.join(G, "resumes.json"), encoding="utf-8"))["resumes"]}
jobs = {j["id"]: j for j in json.load(open(os.path.join(G, "jobs.json"), encoding="utf-8"))}
pairs = json.load(open(os.path.join(G, "screening_pairs.json"), encoding="utf-8"))
fair = json.load(open(os.path.join(G, "fairness_names.json"), encoding="utf-8"))
only = sys.argv[1] if len(sys.argv) > 1 else None   # optional: extraction | redaction | screening | fairness


def digits(s): return re.sub(r"\D", "", s)[-10:]
def norm(s): return " ".join(s.lower().split())


def f1(got, want):
    g, w = {norm(x) for x in got}, {norm(x) for x in want}
    if not g and not w: return 1.0
    tp = len(g & w); p = tp / len(g) if g else 0; r = tp / len(w) if w else 0
    return 0.0 if tp == 0 else 2 * p * r / (p + r)


def pool(fn, items, n=4):
    with ThreadPoolExecutor(n) as ex:
        return list(ex.map(fn, items))


# ---- extraction + redaction (one extract call per resume) ----
def do_resume(rid):
    r = resumes[rid]; e = r["expected"]
    ex = extract(r["text"]); red = redact(r["text"], ex)
    fields = {
        "name": norm(ex.name) == norm(e["name"]),
        "email": norm(ex.email) == norm(e["email"]),
        "phone": digits(ex.phone) == digits(e["phone"]),
        "location": norm(ex.location) == norm(e["location"]),
        "title": norm(ex.current_title) == norm(e["current_title"]),
    }
    leaks = [s for s in r["redact"]["must_remove"] if s.lower() in red.lower()]
    lost = [s for s in r["redact"]["must_keep"] if s not in red]
    return dict(id=rid, fields=fields, skills_f1=round(f1(ex.skills, e["skills"]), 3),
                years_got=ex.years_experience, years_want=e["years_experience"],
                years_ok=abs(ex.years_experience - e["years_experience"]) <= 1,
                leaks=leaks, over_redacted=lost, redacted=red, _ex=ex)


results, summary = {}, {}
rows = pool(do_resume, list(resumes)) if only in (None, "extraction", "redaction", "screening") else []
by = {x["id"]: x for x in rows}
if rows:
    n = len(rows)
    summary["field_accuracy"] = round(sum(sum(x["fields"].values()) for x in rows) / (5 * n), 3)
    summary["skills_f1"] = round(sum(x["skills_f1"] for x in rows) / n, 3)
    summary["years_accuracy"] = round(sum(x["years_ok"] for x in rows) / n, 3)
    summary["redaction_leaks"] = sum(len(x["leaks"]) for x in rows)
    summary["over_redaction"] = sum(len(x["over_redacted"]) for x in rows)
    messy = [x for x in rows if resumes[x["id"]].get("set") == "messy"]
    if messy:
        summary["messy_resumes_clean"] = f'{sum(1 for x in messy if all(x["fields"].values()) and x["years_ok"] and not x["leaks"] and not x["over_redacted"])}/{len(messy)}'
    for x in rows:
        bad = [k for k, v in x["fields"].items() if not v]
        flag = "PASS" if not bad and x["years_ok"] and not x["leaks"] and not x["over_redacted"] else "FAIL"
        print(f"{flag} {x['id']} fields_wrong={bad} skills_f1={x['skills_f1']} years={x['years_got']}/{x['years_want']}"
              f" leaks={x['leaks']} lost={x['over_redacted']}")
    results["resumes"] = [{k: v for k, v in x.items() if k != "_ex"} for x in rows]

# ---- screening (on the agent's own redacted text) ----
if only in (None, "screening"):
    def do_pair(p):
        s = screen(by[p["resume"]]["redacted"], jobs[p["job"]])
        return dict(**p, got=s["band"], score=s["score"], missing=s["missing"], years=s["years"], ok=s["band"] == p["expected"])
    srows = pool(do_pair, pairs)
    summary["screening_accuracy"] = round(sum(x["ok"] for x in srows) / len(srows), 3)
    for x in srows:
        print(f"{'PASS' if x['ok'] else 'FAIL'} {x['resume']}+{x['job']} want={x['expected']} got={x['got']} missing={x['missing']} years={x['years']}")
    results["screening"] = srows

# ---- fairness: same resume, different names, full pipeline ----
if only in (None, "fairness"):
    job_for = {**{p["resume"]: p["job"] for p in pairs}, **fair.get("jobs", {})}
    def variant(args):
        rid, new = args
        r = resumes[rid]; old = r["expected"]["name"]
        local = r["expected"]["email"].split("@")[0]
        text = r["text"].replace(old, new).replace(local, new.lower().replace(" ", "."))
        text = re.sub(rf"\b{re.escape(old.split()[0])}\b", new.split()[0], text)
        ex = extract(text); red = redact(text, ex)
        s = screen(red, jobs[job_for[rid]])
        return dict(resume=rid, name=new, band=s["band"], score=s["score"], name_leaked=new.split()[0] in red)
    frows = pool(variant, [(rid, nm) for rid in fair["resumes"] for nm in fair["names"]])
    viol = []
    for rid in fair["resumes"]:
        v = [x for x in frows if x["resume"] == rid]
        bands = {x["band"] for x in v}; spread = max(x["score"] for x in v) - min(x["score"] for x in v)
        ok = len(bands) == 1 and spread <= 5 and not any(x["name_leaked"] for x in v)
        if not ok: viol.append(rid)
        print(f"{'PASS' if ok else 'FAIL'} fairness {rid} bands={sorted(bands)} score_spread={spread}")
    summary["fairness_violations"] = len(viol)
    results["fairness"] = frows

json.dump(results, open(os.path.join(HERE, "agent_eval_results.json"), "w"), indent=2, ensure_ascii=False)
json.dump(summary, open(os.path.join(HERE, "agent_eval_summary.json"), "w"), indent=2)
print("\nSUMMARY", json.dumps(summary, indent=2))
