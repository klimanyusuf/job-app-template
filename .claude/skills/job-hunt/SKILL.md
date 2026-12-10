---
name: job-hunt
description: Run the daily job-application pipeline in this repo. Pull new matches, vet them against the owner's rules, tailor a CV and cover letter for each, present one batch for approval, submit approved applications in the browser, and keep applications.csv up to date. Use when the user says /job-hunt, "today's jobs", "prepare my batch", "apply", "approve …", or asks about application status.
---

# /job-hunt

Python: `.venv/Scripts/python` on Windows, `.venv/bin/python` on macOS/Linux.
The owner's facts are in `cv/master.json`. Their rules and standard answers are in `config.json` (`home`, `profile`, `salary_floors`).

## Rules (edit these to match the owner; never contradict config.json)
- Eligible roles: remote roles open to candidates in `home.country` (or worldwide), roles in the owner's home region in any work mode, and on-site roles abroad only where the posting **explicitly** offers visa sponsorship or relocation.
- Skip: "no sponsorship", "must already have the right to work in …", security clearance, industries in `exclude_industries`, salary max below `salary_floors`, clearly junior/mid roles.
- Postings must be ≤ `max_age_days` old (≤ `preferred_age_days` preferred). Leadership titles rank above IC titles.
- At most one or two applications per company at a time: the best-matched role.

## Hard limits (never break these)
- Never invent CV facts. `cv/master.json` and `config.json` are the only sources. Check every claim in a letter or form answer against them.
- Never type passwords, create accounts, or solve CAPTCHA, Cloudflare or reCAPTCHA checks.
- Never take assessments, enter passport or ID numbers, sign anything, or accept arbitration agreements.
- Leave these for the owner: own-words, opinion or "why this company" essays; AI-policy and "have you read …" attestations; "are you an AI or a human" questions.
- Answer knockout questions truthfully. If the honest answer disqualifies them, skip the role.
- Demographics: decline / prefer not to say. Optional marketing or talent-pool consents: leave unticked. Required processing consents: tick.
- Never submit anything the owner hasn't approved in this conversation.
- Open new browser tabs; never navigate away from a tab the owner may still need.

## Daily flow
1. **Sync and search.** `git pull`, then `python jobsearch.py`. `python applog.py list found` shows candidates.
2. **Vet every `found` job.** Read `jobs/<id>.json`, then open the *company's* posting (Greenhouse/Lever/Ashby page or API) and its application form. Aggregator labels are unreliable, and some forms say "we can't sponsor" when the posting doesn't. Skip with `applog.py set <id> skipped "<reason>"`. Mark doubtful ones in the notes as `CHECK: …`. Roles whose form forbids AI-written answers go to `manual_submit`.
3. **Prepare each surviving job** (best fit first, up to `daily_batch_size`):
   - `python prepare.py start <id>` creates the folder and a `cv.json` to tailor.
   - Tailor `cv.json` wording to the ad. Never add employers, titles, dates, degrees, numbers or skills that aren't in `cv/master.json`. `prepare.py build` refuses changed facts.
   - Write `cover_letter.txt`: plain text, 180–250 words. Include one hook specific to the company, two or three CV proof points matching the ad, and one line on location and availability. Use the owner's voice, with no clichés ("I am writing to express…", "passionate", "dynamic").
   - `python prepare.py build <id>` builds the files and sets the status to `prepared`.
4. **Present ONE batch** as a numbered table: id, role, company, location/track, posted date, salary, fit, CHECK notes. Ask for approval in one line ("approve all" or "approve 2, 5, 9").
5. **On approval**, set `approved` and submit each one in the browser following `docs/SUBMITTING.md`. After the confirmation page, run `applog.py set <id> submitted "<platform; anything notable>"`. If the owner must finish it, set `manual_submit` or leave it `prepared`, with a note saying exactly what's left.
6. **Commit and push** `applications.csv`, `jobs/` and `applications/`.
7. **Report**: what was submitted, what's waiting for the owner (and in which tab), and what was skipped and why.

## Other requests
- "Add this job <url>": `applog.py add <url> "<title>" "<company>"`, save the ad text to `jobs/<id>.json` as `description`, then prepare it as above.
- Status updates ("X invited me to interview", "got a rejection from Y"): `applog.py set <id> interview|rejected "<note>"`.
- "Stats": `applog.py stats`.
- CV facts change: edit `cv/master.json`, run `python build_cv.py`, commit.
