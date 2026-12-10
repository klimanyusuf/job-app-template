# job-app: a job-search pipeline run with Claude Code

This repo finds jobs, checks them against your rules, tailors a CV and cover letter for each one, and keeps a log of every application. Claude Code does the reading, writing and form-filling. You approve each batch and answer anything that needs your own words.

It was built by a senior engineer applying from Nigeria. That's why it has three "tracks": remote roles open worldwide, local roles, and relocation roles with visa sponsorship. Everything that's specific to one person lives in two files, `config.json` and `cv/master.json`. Change those two and it works for you.

## What it does

1. **Search.** `jobsearch.py` pulls postings from public feeds (Remotive, Remote OK, Himalayas, We Work Remotely, Arbeitnow, Jobicy, Working Nomads, Hacker News "Who is hiring") and from company boards on Greenhouse, Lever, Ashby, Workable and SmartRecruiters. It scores each one and logs new matches in `applications.csv`.
2. **Vet.** Claude reads each match, opens the company's own posting, and skips roles you can't get: wrong country, "no sponsorship", must-haves you don't meet, salary below your floor, excluded industries.
3. **Prepare.** `prepare.py` makes a folder per job containing a tailored CV and a cover letter, as DOCX and PDF. A fact check stops it if the tailored CV invents an employer, title, date or degree that isn't in your master CV.
4. **Approve.** Claude shows you one batch as a table. Nothing is submitted until you approve it.
5. **Submit.** Claude fills the application forms in your browser (Claude in Chrome) and uploads the files. It leaves CAPTCHAs, logins, assessments, legal attestations and personal essays to you.
6. **Track.** Every status change goes into `applications.csv`: found, prepared, submitted, interview, rejected and so on.

## Files

| File | What it does |
|---|---|
| `config.json` | Your rules: target titles, excluded words and locations, sponsorship phrases, salary floors, home country, company boards to watch, and `profile` (the standard answers used on forms) |
| `cv/master.json` | Your CV and the only source of facts. Everything else is derived from it. |
| `jobsearch.py` | Fetches, filters and scores jobs, then adds new matches to the log. `--dry-run` prints without logging. |
| `applog.py` | The application log: `list [status]`, `add <url> [title] [company]`, `set <id> <status> [note]`, `stats` |
| `prepare.py` | `start <id>` creates `applications/<id>_<company>_<title>/` with `cv.json` to tailor. `build <id>` checks the facts and builds the CV and cover letter. |
| `build_cv.py` | Builds an ATS-friendly CV (single column, no tables) as DOCX and PDF from any CV JSON |
| `.claude/skills/job-hunt/SKILL.md` | The instructions Claude follows when you type `/job-hunt` |
| `docs/SUBMITTING.md` | How Claude fills Ashby, Greenhouse, Lever, Workable and Indeed forms, and what it must leave to you |
| `.github/workflows/daily-search.yml` | Optional: runs the search every morning on GitHub Actions and commits new matches |
| `applications.csv`, `jobs/`, `applications/` | Your log, the saved postings and the per-job folders. They start empty. |

## Set it up for yourself

1. **Use this repo as a template** on GitHub. Keep your copy **private**: it will hold your contact details and applications.
2. Install Python 3.11+ and the dependencies:
   ```
   python -m venv .venv
   .venv/Scripts/pip install -r requirements.txt      # Windows
   .venv/bin/pip install -r requirements.txt          # macOS/Linux
   ```
   The PDF builder uses Calibri on Windows, and Carlito, Liberation Sans or Arial elsewhere.
3. **Write `cv/master.json`.** Replace the example person with your real CV. Use one bullet per achievement, each with a fact and a number. `headline_variants` and `summary_variants` hold alternative headlines and summaries for different role families (manager, AI engineer, security engineer and so on). `prepare.py` picks one per job. Build it with `python build_cv.py` and check the PDF.
4. **Edit `config.json`:**
   - `home`: your country, two-letter country code, cities and local currency.
   - `profile`: your name, email, phone, LinkedIn, work authorization, sponsorship answer, notice period and salary expectations. Claude copies these onto forms, so only put true answers here.
   - `target_titles` and `ic_titles`: the roles you want. Leadership titles rank above IC titles by `ic_title_penalty` points.
   - `exclude_title_words`, `exclude_location_patterns`, `exclude_industries`: hard no's.
   - `salary_floors`: `remote_usd` and `relocation_usd` (annual USD), `africa_usd` (regional roles, annual USD) and `local_annual` (annual, in your local currency).
   - `ats_boards`: company slugs to watch directly, e.g. `"ashby": ["openai", "linear"]`. The list that ships is a starting set of tech companies.
   - `rss_feeds`: local job boards with RSS feeds.
   - `max_age_days` and `preferred_age_days`: how fresh a posting must be.
5. **Edit the rules in `.claude/skills/job-hunt/SKILL.md`** so they match yours: who you can work for, pay floors, industries you avoid.
6. Run a first search: `python jobsearch.py --dry-run`, then `python jobsearch.py`.

## Daily use with Claude Code

Open Claude Code in the repo and type `/job-hunt`, or say "today's jobs". Claude then:

- pulls new matches and vets them;
- prepares the survivors and shows you one numbered batch;
- after you reply "approve all" or "approve 2, 5, 9", fills and submits each form in Chrome;
- logs every result, then commits and pushes.

Other things you can say:

- "Add this job <url>". Use this for LinkedIn, Indeed or anything the search doesn't cover. Claude logs it and prepares it.
- "Monzo invited me to interview", or "got a rejection from X". Claude updates the status.
- "Stats". Claude runs `applog.py stats`.

**Running two sessions (optional).** For large volumes, run one Claude Code session that only searches and prepares rows, and a second that only submits, logs, commits and pushes. The search session hands rows to the submit session. Only the submit session commits, so the two never fight over `applications.csv`.

## Ground rules Claude follows

These live in the skill file. Keep them, because they protect you.

- **No invented facts.** The CV, cover letters and form answers use only what's in `cv/master.json` and `config.json`. `prepare.py build` refuses a tailored CV with a new employer, title, date or degree.
- **You approve before anything is sent.**
- **Left to you:** CAPTCHAs and bot checks, logins and account creation, passwords, ID or passport numbers, assessments, e-signatures, arbitration and legal attestations, "AI or human?" questions, and questions asking for your own words ("why us", "tell us about a time…").
- **Knockout questions are answered truthfully**, even when the honest answer screens you out. The role is then skipped.
- **Demographic questions:** decline or prefer not to say. **Optional marketing or talent-pool consents:** left unticked. **Required data-processing consents:** ticked.
- **Some forms ban AI-written applications** (Canonical, for example). Those are flagged for you to do yourself.

## Statuses

`found` → `prepared` → `approved` → `submitted` (or `manual_submit` when you have to finish it), then `interview`, `offer`, `rejected` or `no_response`. `skipped` means it was ruled out, with the reason in `notes`.

## Lessons from about 200 applications

- **Aggregator location labels are often wrong.** Always read the company's own posting and application form. Some say "we can't sponsor" only on the form.
- **Relocation roles get filtered out fast.** For most companies, the sponsorship question decides it before anyone reads the CV. Remote roles open to your country, and local roles, convert much better.
- **Apply once per company**, to the best-matched role. Three applications to one company in a week tends to get three rejections.
- **Some platforms limit you.** Mistral, for example, allows 3 applications per person every 90 days.
- **A referral beats volume.** Use the log to pick your top targets and message an engineering manager there.

## Privacy

Your copy of this repo will contain personal data. Keep it private. Don't commit `.env` files, cookies, browser profiles or passwords. The `.gitignore` already excludes the common ones.

## License

MIT. See [LICENSE](LICENSE).
