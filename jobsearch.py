"""Find remote engineering-leadership jobs, score them, and add new ones to the log.

Usage: .venv/Scripts/python jobsearch.py            # fetch all sources
       .venv/Scripts/python jobsearch.py --dry-run  # print matches, don't log

Sources: public job feeds (Remotive, Remote OK, Himalayas, We Work Remotely RSS)
and company boards on Greenhouse / Lever / Ashby listed in config.json.
LinkedIn and Indeed are NOT scraped (their terms forbid it): add those with
`applog.py add <url>` instead.
"""
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import applog

ROOT = Path(__file__).parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
HOME = CFG["home"]
HOME_COUNTRY = HOME["country"].lower()
HOME_PLACES = tuple([HOME_COUNTRY] + [c.lower() for c in HOME.get("cities", [])])
UA = {"User-Agent": "Mozilla/5.0 (personal job search script)"}


def get(url, as_json=True):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read().decode("utf-8", "replace")
    return json.loads(data) if as_json else data


def strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()


# ---------- sources: each returns dicts with title, company, location, url, description, source
SEARCHES = ["fractional cto", "senior ai engineer", "senior software engineer", "senior full stack engineer", "technical program manager", "engineering manager", "head of engineering", "vp engineering", "vp of engineering", "cto",
            "chief technology officer", "director of engineering", "head of technology", "head of ai"]


def remotive():
    out = []
    urls = [f"https://remotive.com/api/remote-jobs?category={c}" for c in ("software-dev", "devops", "data", "product")]
    urls += [f"https://remotive.com/api/remote-jobs?search={q.replace(' ', '%20')}" for q in SEARCHES]
    for u in urls:
        for j in get(u).get("jobs", []):
            out.append(dict(title=j["title"], company=j["company_name"], location=j.get("candidate_required_location", ""),
                            url=j["url"], description=strip(j.get("description")), source="remotive", posted=j.get("publication_date", "")[:10],
                            salary_text=j.get("salary") or ""))
    return out


def remoteok():
    out = []
    for j in get("https://remoteok.com/api")[1:]:  # first item is a legal notice
        out.append(dict(title=j.get("position", ""), company=j.get("company", ""), location=j.get("location", "") or "Remote",
                        url=j.get("url", ""), description=strip(j.get("description")), source="remoteok", posted=(j.get("date") or "")[:10],
                        salary_max=j.get("salary_max") or None, salary_currency="USD", salary_period="annual"))
    return out


def himalayas():
    out = []
    urls = [f"https://himalayas.app/jobs/api?limit=20&offset={o}" for o in (0, 20, 40)]
    urls += [f"https://himalayas.app/jobs/api/search?q={q.replace(' ', '%20')}&page={p}" for q in SEARCHES for p in (1, 2)]
    # Roles Himalayas marks as open to candidates in your home country (worldwide or listed) - the richest source
    urls += [f"https://himalayas.app/jobs/api/search?q={q.replace(' ', '%20')}&country={HOME['country_code']}&page={p}" for q in SEARCHES for p in (1, 2, 3)]
    import time
    for u in urls:
        time.sleep(1.5)  # Himalayas rate-limits bursts (HTTP 429)
        try:
            data = get(u)
        except Exception as e:
            if "429" in str(e):
                time.sleep(20)
                try:
                    data = get(u)
                except Exception:
                    continue
            else:
                continue
        for j in data.get("jobs", []):
            locs = j.get("locationRestrictions") or []
            out.append(dict(title=j.get("title", ""), company=j.get("companyName", ""),
                            location=", ".join(locs) if locs else "Worldwide", url=j.get("applicationLink") or j.get("guid", ""),
                            description=strip(j.get("description") or j.get("excerpt")), source="himalayas", posted=j.get("pubDate", ""),
                            salary_max=j.get("maxSalary"), salary_currency=j.get("currency") or "USD",
                            salary_period=j.get("salaryPeriod") or "annual"))
    return out


def weworkremotely():
    out = []
    for feed in ("remote-programming-jobs", "remote-devops-sysadmin-jobs", "remote-management-and-finance-jobs", "remote-back-end-programming-jobs", "remote-full-stack-programming-jobs"):
        root = ET.fromstring(get(f"https://weworkremotely.com/categories/{feed}.rss", as_json=False))
        for it in root.iter("item"):
            t = it.findtext("title") or ""
            company, _, title = t.partition(":")
            out.append(dict(title=title.strip() or t, company=company.strip(), location=it.findtext("region") or "Remote",
                            url=it.findtext("link") or "", description=strip(it.findtext("description")), source="weworkremotely",
                            posted=it.findtext("pubDate") or ""))
    return out


BOARD_ERRORS = []


def board_get(url):
    """One company board failing (rate limit, renamed slug) must not stop the others."""
    try:
        return get(url)
    except Exception as e:
        BOARD_ERRORS.append(f"{url.split('/')[2]} {url.rstrip('/').split('/')[-1][:40]}: {e}")
        return {}


def ats_boards():
    out, b = [], CFG.get("ats_boards", {})
    for slug in b.get("greenhouse", []):
        for j in board_get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true").get("jobs", []):
            out.append(dict(title=j["title"], company=slug, location=(j.get("location") or {}).get("name", ""), url=j["absolute_url"],
                            description=strip(j.get("content")), source="greenhouse", posted=j.get("first_published") or j.get("updated_at", "")))
    for slug in b.get("lever", []):
        for j in board_get(f"https://api.lever.co/v0/postings/{slug}?mode=json"):
            out.append(dict(title=j["text"], company=slug, location=(j.get("categories") or {}).get("location", ""), url=j["hostedUrl"],
                            description=strip(j.get("descriptionPlain") or j.get("description")), source="lever", posted=j.get("createdAt", "")))
    for slug in b.get("ashby", []):
        for j in board_get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}").get("jobs", []):
            out.append(dict(title=j["title"], company=slug, location=j.get("location", ""), url=j["jobUrl"],
                            description=strip(j.get("descriptionPlain")), source="ashby", posted=(j.get("publishedAt") or "")[:10]))
    for slug in b.get("workable", []):
        for j in board_get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}").get("jobs", []):
            loc = "Remote" if j.get("telecommuting") else ", ".join(x for x in (j.get("city"), j.get("country")) if x)
            out.append(dict(title=j["title"], company=slug, location=loc, url=j.get("url") or j.get("shortlink", ""),
                            description=strip(j.get("description", "")), source="workable", posted=j.get("published_on") or j.get("created_at", "")))
    for slug in b.get("smartrecruiters", []):
        for j in board_get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100").get("content", []):
            l = j.get("location") or {}
            loc = "Remote" if l.get("remote") else ", ".join(x for x in (l.get("city"), l.get("country")) if x)
            out.append(dict(title=j["name"], company=slug, location=loc, url=f"https://jobs.smartrecruiters.com/{slug}/{j['id']}",
                            description="", source="smartrecruiters", posted=j.get("releasedDate", "")))
    return out


def african_boards():
    """Local / regional job boards that publish RSS (config rss_feeds). Titles look like 'Head of Engineering at Acme Ltd'."""
    out = []
    for f in CFG.get("rss_feeds", []):
        root = ET.fromstring(get(f["url"], as_json=False))
        for it in root.iter("item"):
            t = strip(it.findtext("title"))
            title, _, company = t.partition(" at ")
            desc = strip(it.findtext("description") or "")
            out.append(dict(title=title.strip(), company=(company or "").strip(), location=f["region"],
                            url=it.findtext("link") or "", description=desc, source=f["url"].split("/")[2], posted=it.findtext("pubDate") or ""))
    return out


def arbeitnow():
    out = []
    for u in ["https://www.arbeitnow.com/api/job-board-api?page=1", "https://www.arbeitnow.com/api/job-board-api?page=2",
              "https://www.arbeitnow.com/api/job-board-api?visa_sponsorship=true",
              "https://www.arbeitnow.com/api/job-board-api?visa_sponsorship=true&page=2"]:
        for j in get(u).get("data", []):
            tags = " ".join(j.get("tags") or [])
            desc = strip(j.get("description")) + (" visa sponsorship" if "visa_sponsorship=true" in u else "")
            out.append(dict(title=j["title"], company=j["company_name"], location=("Remote" if j.get("remote") else j.get("location", "")),
                            url=j["url"], description=desc + " " + tags, source="arbeitnow", posted=j.get("created_at", "")))
    return out


def jobicy():
    out = []
    for u in ["https://jobicy.com/api/v2/remote-jobs?count=100", "https://jobicy.com/api/v2/remote-jobs?count=100&industry=engineering",
              "https://jobicy.com/api/v2/remote-jobs?count=100&industry=management"]:
        for j in get(u).get("jobs", []):
            out.append(dict(title=j["jobTitle"], company=j["companyName"], location=j.get("jobGeo", "") or "Remote", url=j["url"],
                            description=strip(j.get("jobDescription") or j.get("jobExcerpt")), source="jobicy", posted=j.get("pubDate", "")))
    return out


def workingnomads():
    return [dict(title=j["title"], company=j["company_name"], location=j.get("location", "") or "Remote", url=j["url"],
                 description=strip(j.get("description")), source="workingnomads", posted=j.get("pub_date", ""))
            for j in get("https://www.workingnomads.com/api/exposed_jobs/")]


def hackernews():
    """Latest monthly 'Ask HN: Who is hiring?' thread; each top-level comment is one job."""
    hits = get("https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&query=who%20is%20hiring")["hits"]
    story = next(h for h in hits if h["title"].lower().startswith("ask hn: who is hiring"))
    out = []
    for c in get(f"https://hn.algolia.com/api/v1/items/{story['objectID']}").get("children", []):
        text = c.get("text") or ""
        first = strip(re.split(r"<p>|\n", text, maxsplit=1)[0])
        if not first or "|" not in first:
            continue
        parts = [p.strip() for p in first.split("|")]
        loc = " ".join(p for p in parts[1:] if re.search(r"remote|onsite|hybrid|visa|[A-Z][a-z]+, ", p, re.I))
        out.append(dict(title=first[:200], company=parts[0][:60], location=loc or "",
                        url=f"https://news.ycombinator.com/item?id={c['id']}", description=strip(text),
                        source="hackernews", posted=c.get("created_at", "")))
    return out


SOURCES = [remotive, remoteok, himalayas, weworkremotely, arbeitnow, jobicy, workingnomads, hackernews, ats_boards, african_boards]


# ---------- salary
def annual_max(job):
    """(max annual salary, currency) or (None, None) when the ad gives no salary."""
    mult = {"annual": 1, "year": 1, "yearly": 1, "month": 12, "monthly": 12, "hour": 2000, "hourly": 2000, "week": 52, "day": 230}
    if job.get("salary_max"):
        return float(job["salary_max"]) * mult.get(str(job.get("salary_period", "annual")).lower(), 1), job.get("salary_currency") or "USD"
    t = (job.get("salary_text") or "").lower().replace(",", "")
    if not t:  # some feeds (Arbeitnow) only state pay inside the description
        m = re.search(r"(?:compensation|salary|pay range|base salary)\s*:?\s*([€£$₦][^.\n]{0,40}?\d[\d.,]*\s*k?(?:\s*[–-]\s*[€£$₦]?\s*\d[\d.,]*\s*k?)?)",
                      job.get("description") or "", re.I)
        t = m.group(1).lower().replace(",", "") if m else ""
    nums = [float(n) * (1000 if k else 1) for n, k in re.findall(r"(\d+(?:\.\d+)?)\s*(k?)", t)]
    if not nums:
        return None, None
    cur = "GBP" if "£" in t or "gbp" in t else "EUR" if "€" in t or "eur" in t else "NGN" if "₦" in t or "ngn" in t else "USD"
    per = next((p for p in ("hour", "month", "week", "day") if p in t), "annual")
    return max(nums) * mult[per], cur


def below_floor(job, track):
    amount, cur = annual_max(job)
    if amount is None:
        return None
    f = CFG["salary_floors"]
    if cur == HOME.get("local_currency"):
        floor, val = f["local_annual"], amount
    else:
        val = amount * CFG["fx_to_usd"].get(cur, 1)
        floor = f["africa_usd"] if track == "africa" else f["remote_usd"]
    return f"salary max {cur} {amount:,.0f}/yr below floor" if val < floor else None


# ---------- posting age
def posted_date(raw):
    """Normalise the many feed date formats to a date (or None)."""
    from datetime import datetime, timezone
    from email.utils import parsedate_to_datetime
    if raw in (None, ""):
        return None
    try:
        if isinstance(raw, (int, float)) or str(raw).isdigit():
            n = float(raw)
            return datetime.fromtimestamp(n / 1000 if n > 1e11 else n, timezone.utc).date()
        raw = str(raw)
        if re.match(r"\d{4}-\d{2}-\d{2}", raw):
            return datetime.fromisoformat(raw[:10]).date()
        return parsedate_to_datetime(raw).date()
    except Exception:
        return None


def age_days(job):
    from datetime import date
    d = posted_date(job.get("posted"))
    return (date.today() - d).days if d else None


# ---------- matching
def title_match(title):
    t = title.lower()
    if any(w in t for w in CFG["exclude_title_words"]):
        return None
    for want in CFG["target_titles"] + CFG.get("ic_titles", []):
        if re.search(rf"(^|[^a-z]){re.escape(want)}([^a-z]|$)", t):
            return want
    return None


WORLD = ("worldwide", "anywhere", "global", "emea") + (HOME_COUNTRY,)
RESTRICTED = ("usa", "us", "u.s.", "united states", "canada", "uk", "united kingdom", "germany", "france", "spain",
              "netherlands", "india", "brazil", "mexico", "latam", "latin america", "australia", "poland", "portugal",
              "ireland", "singapore", "japan", "apac", "north america", "americas", "europe", "eu", "cet", "est", "pst")


def has_word(text, words):
    return [w for w in words if re.search(rf"(^|[^a-z.]){re.escape(w)}([^a-z]|$)", text)]


def score(job):
    s, why = _score(job)
    want = title_match(job["title"])
    if s and want in CFG.get("ic_titles", []):
        s -= CFG.get("ic_title_penalty", 10)  # leadership roles rank first
        why += "; family=ic"
    if s:
        if has_word((job["title"] + " " + job["company"] + " " + job["description"][:3000]).lower(), CFG["exclude_industries"]):
            return 0, "excluded industry"
        low = below_floor(job, "africa" if "track=africa" in why else "remote")
        if low:
            return 0, low
    return s, why


def _score(job):
    """0-100 fit score: title (50), remote-worldwide eligibility (25), keyword overlap (25)."""
    want = title_match(job["title"])
    if not want:
        return 0, "title not a target role"
    loc = (job["location"] + " " + job["description"][:1500]).lower()
    if any(p in loc for p in CFG["exclude_location_patterns"]):
        return 0, "location restricted"
    full = (job["title"] + " " + job["location"] + " " + job["description"]).lower()
    # Track 2: home-country / home-region roles in any work mode (on-site, hybrid, remote)
    loc_l = job["location"].lower()
    long_list = loc_l.count(",") >= 25  # aggregator "worldwide" list: eligible only if your country is in it
    if long_list:
        if HOME_COUNTRY not in loc_l:
            return 0, f"country list excludes {HOME_COUNTRY}"
    elif has_word((job["title"] + " " + loc_l), HOME_PLACES):
        return 75 + keyword_points(job), f"track=africa; title={want}"
    elif has_word((job["title"] + " " + loc_l), CFG["africa_locations"]):
        return 65 + keyword_points(job), f"track=africa CHECK work rights ({job['location'][:30]}); title={want}"
    # Track 3: relocation / visa sponsorship offered, any country
    sponsor_no = [p for p in CFG["sponsorship_negative"] if p in full]
    # catch phrasings like "visa sponsorship, including H-1B transfers, is not available"
    if re.search(r"sponsor\w*[^.]{0,80}(not|isn't|is not|unable|no longer)[^.]{0,20}(available|offered|provided|possible|able)", full):
        sponsor_no.append("sponsorship not available (regex)")
    sponsor_yes = [p for p in CFG["sponsorship_positive"] if p in full]
    if sponsor_yes and not sponsor_no:
        return 70 + keyword_points(job), f"track=relocation ({sponsor_yes[0]}); title={want}"
    # Track 1: remote worldwide (everything below)
    if has_word(job["title"].lower(), RESTRICTED):  # e.g. "Engineering Manager | USA | Remote"
        return 0, "title names a restricted country/region"
    # Read the sentences that talk about location; feed labels (e.g. WWR region) are often wrong.
    sentences = re.split(r"(?<=[.!?])\s+|\s{2,}", job["description"][:6000].lower())
    loc_txt = " ".join(x for x in sentences if re.search(
        r"headquarters|location|located|remote|based in|eligible|candidates (in|from)|time ?zone|work from|reside|authori[sz]ed to work", x))
    label = job["location"].lower().strip()
    if job["source"] == "weworkremotely" and "anywhere" in label:
        label = ""  # WWR's "Anywhere in the World" default is unreliable; read the ad instead
    # A feed label naming specific countries (none in your region, not worldwide) means you can't be hired from home.
    if label and label not in ("remote", "anywhere") and not has_word(label, WORLD) and "remote" != label.split(",")[0].strip():
        long_list = label.count(",") >= 25  # Himalayas lists ~all countries for "worldwide" roles
        if not long_list:
            return 0, f"location restricted ({job['location'][:40]})"
    strong = ("worldwide", "anywhere in the world", "work from anywhere", "any country", "any location", HOME_COUNTRY)
    world = has_word(label, WORLD) or has_word(loc_txt, strong)  # weak words like "global" don't count in prose
    restricted = has_word(label, RESTRICTED) or has_word(loc_txt, RESTRICTED)
    countries = "|".join(re.escape(c) for c in RESTRICTED)
    explicit = re.search(
        rf"(remote (within|in|-|–)|[a-z]{{2}}-remote|remote eligible|based in|located in|reside in|open to candidates (based |located )?in"
        rf"|eligible to work in|authori[sz]ed to work in|headquarters: remote -)[^.]{{0,60}}?(^|[^a-z.])({countries})([^a-z]|$)", loc_txt)
    if explicit and not has_word(label, WORLD):
        return 0, f"location restricted ({explicit.group(0)[:60]})"
    s = 50
    if restricted and not world:
        return 0, f"location restricted ({', '.join(restricted[:3])})"
    if world and not restricted:
        s += 25
    else:
        s += 10  # unclear or mixed (e.g. "worldwide" but also "US hours"): needs a human look
    return s + keyword_points(job), f"track=remote; title={want}"


def keyword_points(job):
    text = (job["title"] + " " + job["description"]).lower()
    return min(25, 3 * len(has_word(text, CFG["boost_keywords"])))


def main(dry=False):
    found, errors = [], []
    for src in SOURCES:
        try:
            jobs = src()
            found += jobs
            print(f"{src.__name__}: {len(jobs)} jobs")
        except Exception as e:  # one source failing must not stop the others
            errors.append(f"{src.__name__}: {e}")
    known = applog.known_urls()
    known_keys = {applog.job_key(r["company"], r["title"]) for r in applog.rows()}
    seen, new = set(), []
    for j in found:
        if not j["url"]:
            continue
        key = applog.job_key(j["company"], j["title"])
        if j["url"] in known or key in seen or key in known_keys:
            continue
        seen.add(key)
        age = age_days(j)
        if age is not None and age > CFG["max_age_days"]:
            continue  # stale: likely filled or a pipeline posting
        j["fit_score"], j["fit_reason"] = score(j)
        if j["fit_score"] and age is not None and age <= CFG["preferred_age_days"]:
            j["fit_score"] = min(100, j["fit_score"] + 5)
        j["age_days"] = age
        j["posted"] = str(posted_date(j.get("posted")) or "")
        j["fit_reason"] += f"; posted={'date unknown' if age is None else str(age) + 'd ago'}"
        if j["fit_score"] >= CFG["min_fit_score"]:
            new.append(j)
    new.sort(key=lambda j: -j["fit_score"])
    for j in new:
        print(f'{j["fit_score"]:>3} {("?" if j["age_days"] is None else str(j["age_days"]) + "d"):>4}  {j["title"][:50]:<50} | {j["company"][:25]:<25} | {j["location"][:30]} | {j["source"]}')
    if not dry:
        for j in new:
            applog.add(j, status="found")
    print(f"\n{len(new)} new matching jobs" + ("" if dry else " added to the log") + f" (from {len(found)} scanned).")
    for e in errors + BOARD_ERRORS:
        print("SOURCE ERROR:", e)


if __name__ == "__main__":
    main(dry="--dry-run" in sys.argv)
