"""Application log: one CSV row per job, from 'found' through to the outcome.

Statuses: found -> prepared -> approved -> submitted | manual_submit (you submit: LinkedIn/Indeed)
          then interview / offer / rejected / no_response; or skipped.

CLI:
  applog.py list [status]                 show jobs (optionally by status)
  applog.py add <url> [title] [company]   add a job by hand (e.g. a LinkedIn or Indeed link)
  applog.py set <id> <status> [note]      update status, e.g. applog.py set 12 interview "call 4 Dec"
  applog.py stats                         counts by status
"""
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

LOG = Path(__file__).parent / "applications.csv"
FIELDS = ["id", "date_found", "date_applied", "status", "fit_score", "title", "company", "location", "source",
          "url", "cv_file", "cover_letter_file", "fit_reason", "notes"]


def rows():
    if not LOG.exists():
        return []
    with LOG.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(rs):
    with LOG.open("w", encoding="utf-8-sig", newline="") as f:  # BOM so Excel opens it as UTF-8
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rs)


def known_urls():
    return {r["url"] for r in rows()}


def _norm(s, drop=()):
    s = re.sub(r"\(.*?\)", " ", (s or "").lower())          # "(m/f/d)", "(Python/Django)"
    s = re.sub(r"[^a-z0-9]+", "", " ".join(w for w in re.split(r"\W+", s) if w not in drop))
    return s


def job_key(company, title):
    """Same job across sources: 'The Agile Monkeys' == 'Agile Monkeys', 'Full-Stack' == 'Fullstack'."""
    return (_norm(company, drop={"the", "inc", "ltd", "limited", "llc", "gmbh", "plc", "co", "group"}),
            _norm(title, drop={"m", "f", "d", "w", "x", "remote", "hybrid"}))


def find_duplicate(company, title, url="", exclude_id=None, include_skipped=False):
    """Earlier row for the same job (by URL or normalised company+title).
    add() passes include_skipped=True: a job seen before is never logged again, even if it was skipped
    (skipped rows can hide 'user applied outside this log', e.g. Bain #93 -> #141 on 5 Dec)."""
    k = job_key(company, title)
    for r in rows():
        if r["id"] == str(exclude_id) or (r["status"] == "skipped" and not include_skipped):
            continue
        if (url and r["url"] == url) or (k[0] and k[1] and job_key(r["company"], r["title"]) == k):
            return r
    return None


def add(job, status="found"):
    dup = find_duplicate(job.get("company", ""), job.get("title", ""), job.get("url", ""), include_skipped=True)
    if dup:
        print(f'DUPLICATE: already logged as id {dup["id"]} ({dup["status"]}, {dup["date_applied"] or dup["date_found"]}) - not added')
        return int(dup["id"])
    rs = rows()
    nid = max([int(r["id"]) for r in rs] or [0]) + 1
    rs.append({"id": nid, "date_found": date.today().isoformat(), "date_applied": "", "status": status,
               "fit_score": job.get("fit_score", ""), "title": job.get("title", ""), "company": job.get("company", ""),
               "location": job.get("location", ""), "source": job.get("source", "manual"), "url": job["url"],
               "cv_file": "", "cover_letter_file": "", "fit_reason": job.get("fit_reason", ""), "notes": ""})
    save(rs)
    jobs_dir = LOG.parent / "jobs"
    jobs_dir.mkdir(exist_ok=True)  # keep the full ad so the CV/cover letter can be tailored later
    (jobs_dir / f"{nid}.json").write_text(json.dumps({**job, "id": nid}, ensure_ascii=False, indent=2), encoding="utf-8")
    return nid


def update(jid, **fields):
    rs = rows()
    for r in rs:
        if r["id"] == str(jid):
            if fields.get("status") in ("prepared", "approved", "submitted", "manual_submit"):
                dup = find_duplicate(r["company"], r["title"], r["url"], exclude_id=jid)
                if dup and dup["status"] in ("submitted", "manual_submit", "interview", "offer", "rejected", "no_response"):
                    raise SystemExit(f'STOP: id {jid} duplicates id {dup["id"]} ({dup["status"]} on '
                                     f'{dup["date_applied"]}). Already applied - set {jid} to skipped instead.')
            if fields.get("status") in ("submitted", "manual_submit") and not r["date_applied"]:
                r["date_applied"] = date.today().isoformat()
            for k, v in fields.items():
                if k == "notes" and r["notes"] and v:
                    v = r["notes"] + " | " + v
                r[k] = v
            save(rs)
            return r
    raise SystemExit(f"No job with id {jid}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "list":
        for r in rows():
            if len(a) < 2 or r["status"] == a[1]:
                print(f'{r["id"]:>4} {r["status"]:<13} {r["fit_score"]:>3} {r["title"][:45]:<45} | {r["company"][:22]:<22} | {r["date_applied"] or r["date_found"]}')
    elif a[0] == "add":
        print("Added id", add({"url": a[1], "title": a[2] if len(a) > 2 else "", "company": a[3] if len(a) > 3 else "", "source": "manual"}))
    elif a[0] == "set":
        update(a[1], status=a[2], **({"notes": a[3]} if len(a) > 3 else {}))
        print("Updated", a[1])
    elif a[0] == "stats":
        from collections import Counter
        for k, v in Counter(r["status"] for r in rows()).most_common():
            print(f"{k:<14}{v}")
