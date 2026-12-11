# SQA Job Alert (Bangladesh)

I built this tool for myself while looking for SQA opportunities. It checks Bdjobs, LinkedIn, skill.jobs, NextJobz, Jobgether, company careers pages and remote job boards for SQA / QA / testing jobs in Bangladesh and remote roles open to Bangladesh, and notifies me about postings it hasn't seen before.

## Why I built it
Searching for SQA jobs in Bangladesh by hand was slow and noisy:
- **Openings are scattered.** Some are only on Bdjobs or LinkedIn, some only on a company's own careers page, and some only appear as "We're hiring" posts on LinkedIn.
- **"QA" usually isn't software.** Most QA results are garment, pharma or food quality-control roles.
- **Most remote jobs aren't open to Bangladesh.** They're limited to the US, EU or another region.
- **I kept seeing the same job again.** Postings are reposted and listed on several sites.

## What it does
- **Searches 15+ sources twice a day.** Bdjobs, LinkedIn jobs (public and logged-in search), LinkedIn hiring posts, skill.jobs, NextJobz, my Jobgether matches, about 45 Bangladeshi company careers pages (easy.jobs, Lever, SmartRecruiters, Recruitee and plain HTML), about 20 remote-first companies, and remote boards (Himalayas, Workable, Remote First Jobs, Jobicy, RemoteOK, Working Nomads, We Work Remotely, Remotive, LinkedIn worldwide).
- **Filters out non-software QA.** Regex filters separate software-testing titles from quality-control roles. They're backed by a unit-test suite of about 140 real job titles and look-alikes.
- **Keeps every remote SQA job at my level, labelled with who can apply.** Jobs open worldwide, to Asia/APAC/South Asia, to UTC+6 or to Bangladesh are marked open; jobs limited to other countries are kept too, and so are jobs that don't say. Only jobs asking for up to 4 years and not titled Senior / Lead / Staff are kept.
- **Removes duplicates.** It matches company + title across sources and reposts.
- **Scores each job against my CV.** Playwright, TypeScript, API testing and automation rank higher; Java-only or platform-specific roles rank lower.
- **Tracks my applications.** A local web UI holds the boards: Inbox, Saved for later, Applied (with a follow-up nudge after a week), and Archive. I can add notes to each job.
- **Alerts me about new jobs.** Alerts come by desktop notification, Telegram or email.

Built with Python (standard library only; Playwright, pypdf and the Anthropic SDK are optional), SQLite, a single-page HTML/JS UI, and a Windows scheduled task.

## Setup (Windows)
1. Install Python 3.10+ and clone this repo.
2. Run `py -m jobalert ui` (or double-click `ui.cmd`). On first run `config.example.json` is copied to `config.json`, which holds your own settings and secrets and is not committed (see `.gitignore`). A new install opens on **Profile**, where you set up your search.
3. Optional extras, one line each in `requirements.txt` (`py -m pip install -r requirements.txt`): `pypdf` to read PDF CVs, `playwright` (plus Google Chrome) for the logged-in LinkedIn and Jobgether searches, `anthropic` for AI suggestions from your CV.
4. Install the background check from **Schedule & log** in the UI, or with `.\install_task.ps1`.

Everything else uses the Python standard library.

## Web UI
Double-click `ui.cmd` (or run `py -m jobalert ui`) to open http://127.0.0.1:8765 in your browser. From there you can:
- **Jobs**: two boards, **Bangladesh** and **Global remote**. Search and filter tracked jobs, mark them Saved / Applied / Dismissed, and keep notes on each. **Inbox** shows new jobs. Click **Save for later** on a job you want to apply to later: it leaves every other list and moves to **Saved for later**, one list from both boards, closest deadline first, each showing when you saved it. Click **Mark applied** on a job once you've applied (or **in Easy Apply** on a LinkedIn job you applied to with Easy Apply): it leaves every other list and moves to **Applied**, a single list of your applications from both boards, oldest first, marked "via LinkedIn Easy Apply" where that's how you applied, each showing when you applied (amber after a week, as a follow-up nudge). Click **Applied** again to undo.
  - **Bangladesh** filters by work arrangement: Remote, Hybrid or On-site. Bdjobs, skill.jobs, Lever, easy.jobs and SmartRecruiters say so directly. LinkedIn is labelled with two small extra searches for remote and hybrid jobs. Careers pages and posts are read from the text, defaulting to On-site.
  - **Global remote** holds only jobs you can apply to from Bangladesh, and shows who can apply to each ("Worldwide", "APAC"…). Both boards also filter by experience asked: **Fresher – 1 year**, **2 – 3 years**, **4+ years** or **Experience not stated**. Jobs whose posting doesn't say who can apply show "Who can apply: not stated" and count as open.
  - **Archive:** tick jobs (or "select all shown") and click **Archive** to remove them from your lists. Archived jobs keep their status and notes, stay in the **Archive** tab, don't alert again, and can be restored.
  - **Delete forever:** from the Archive. Deleted jobs' IDs are remembered in `jobs.db`, so a posting that's still online won't come back as new.
- **Profile**: what you're looking for. Add your CV (optional: PDF, Word or text, read on your computer and never stored) to fill in your skills, years and level; pick your roles (16 tech roles, from SQA and Frontend to DevOps, Data and UI/UX), cities and industries; see the search it builds; save. Saving rebuilds the keywords for every site, the title filters, the fit score and the LinkedIn searches, and adds the shared company list (below); notifications, your own companies and logins are kept. With the optional Claude API key (Settings → AI suggestions), Claude also reads the CV and suggests roles, skills and job titles; you pick which to add.
- **Companies**: type a company's name or website and **Find** looks up its careers page: the hiring systems it may use (Lever, Greenhouse, Ashby, SmartRecruiters, Recruitee, easy.jobs) and the careers links on its site, each checked by reading its postings. Add a find with one click. Edit, pause or remove any company, and **Test** one to see every posting it finds and which ones match your filters.
- **Settings**: edit keywords, sources, filters (with a live "would this title be kept?" tester) and notification channels, then send a test notification.
- **Schedule & log**: install, pause, resume or remove the background task, change how often it runs, and read the log.

"Check now" runs a check immediately. The UI only listens on localhost and stops when you close its window.

## Command line
| Command | What it does |
|---|---|
| `py -m jobalert ui [--port 8765] [--no-browser]` | Start the web UI |
| `py -m jobalert` | Check now and notify about new jobs |
| `py -m jobalert check --all` | Same, and check every company page, LinkedIn posts and Jobgether even if they aren't due yet |
| `py -m jobalert list` | List all tracked jobs, newest first |
| `py -m jobalert test` | Send a test notification through every enabled channel |
| `py -m jobalert.cv MyCV.pdf` | Show what your CV shows: skills, years, level, roles that fit |
| `py -m jobalert.profile --roles frontend backend --level mid --skills react laravel` | Print the search a profile would build, without saving |
| `py -m jobalert.sources.discover "Brain Station 23"` | Find a company's careers page from its name or website, with its current postings |
| `py -m jobalert.sources.jobgether --login` / `--status` / `--search` | Log in to Jobgether, check the session, or print your matches |
| `py -m unittest discover -s tests` | Run the tests |
| `.\install_task.ps1 [-IntervalMinutes 30] [-FirstRun "09:00"]` | (Re)register the scheduled task; currently `-IntervalMinutes 720 -FirstRun "09:00"` = 9 AM and 9 PM daily |
| `py sqa_jobs.py [--all\|--list\|--test]`, `py app.py` | The old commands, still working |
| `Unregister-ScheduledTask -TaskName "SQA Job Alert" -Confirm:$false` | Stop the scheduled checks |

**Duplicates:** a job is tracked once even when several sources list it or it's reposted: jobs are matched by company + title, ignoring tags like "(Remote)", "| Contract", "(m/f/d)", company suffixes (Ltd, Inc…) and punctuation (`dup_key` in `jobalert/dedupe.py`; tests in `tests/test_filters.py`). A job you delete forever stays gone from every source.

Files: everything personal lives in the data folder (this folder, or the one the `JOBALERT_HOME` environment variable names): `config.json`, `jobs.db` (seen jobs), `jobs.html` (report of tracked jobs, leaving out applied and archived ones; new ones highlighted), `sqa_jobs.log`. These are personal and are not committed.

## LinkedIn
LinkedIn's public job search is rate-limited (HTTP 429), so `linkedin.keywords` are sent as one combined search (`SQA OR "QA Automation" OR Playwright …`) ranked by relevance, over the last 30 days. Paging stops after `stop_after_empty_pages` (default 4) pages in a row without a QA match, or when results run out (about 7 pages for Bangladesh), which is usually 5–8 requests per run. The combined search only reaches about 10 SQA jobs in Bangladesh, so `linkedin.extra_searches` (SQA, Software Tester, SDET, QA Intern…) also run as their own searches: `extra_per_run` (4) per check, taking turns, so each comes round every couple of days. LinkedIn allows about one request a minute, so pages are `delay_seconds` (15) apart plus a random extra; on a 429 the script waits at least a minute and retries. A check now takes longer (roughly 20–40 minutes), which is fine for the background task. The same role posted for several cities is kept once.

### LinkedIn hiring posts (uses your account)
Optional source for "We're hiring an SQA engineer…" posts, which aren't job listings and need a logged-in session. LinkedIn's User Agreement doesn't allow automated access to logged-in pages and it can restrict accounts that use it, so this runs slowly: the searches in `linkedin_posts.queries` (15 of them, past week, newest first), at most every `check_every_hours` (default 6), scrolling `scrolls` (10) screens each at reading pace.
- **Log in once:** Settings → LinkedIn hiring posts → *Log in to LinkedIn* (or `py -m jobalert.sources.linkedin_browser --login`). A Chrome window opens on a separate profile stored in `linkedin_session/`, and you sign in yourself. Your password isn't saved by this code. Your everyday Chrome profile isn't used, because Chrome doesn't allow automating it.
- **What counts:** posts are kept only if they mention a place in Bangladesh, are hiring (not #OpenToWork), and name a QA role your filters accept. The link is the post's apply link, or the poster's profile.
- **Security checks:** if LinkedIn shows a security check or logs you out, the search stops, you get one desktop notification, and Settings asks you to log in again.
- `linkedin_session/` holds your LinkedIn login cookies; don't share or commit it. Requires `py -m pip install playwright` and Google Chrome.

### LinkedIn job search, logged in (uses your account)
The public search above reaches only about 10 SQA jobs in Bangladesh; logged in, LinkedIn returns every result (80 for "SQA" alone in a month). `linkedin_jobs` runs that search with the same `linkedin_session/` login, under the same rules: slow, and it stops and asks you to log in again at a security check.
- **What runs:** `per_run` (3) of `linkedin_jobs.keywords` (27: SQA, QA Engineer, Junior QA, QA Executive, Automation Tester, Playwright…) per check, taking turns, so each comes round every 4–5 days; at most every `check_every_hours` (12). Each keyword reads up to `pages` (4) pages of 25 jobs posted within `linkedin.posted_within_seconds`, 20–40 seconds apart, so a check spends roughly 5 minutes here. Every keyword returned the same ~7 Bangladesh QA jobs in testing, so a few per check is enough.
- **Bangladesh:** LinkedIn's newer job search ignores a typed location and falls back to your account's own, so the search passes LinkedIn's id for Bangladesh (`geo_id`).
- Jobs share their id with the public search, so a job found by both is tracked once. The card's "(Remote)", "(Hybrid)" or "(On-site)" sets the work arrangement.
- Try it from the command line: `py -m jobalert.sources.linkedin_browser --jobs` (this run's keywords) or `py -m jobalert.sources.linkedin_browser --jobs SQA "QA Engineer"`.

## skill.jobs and NextJobz
Two smaller Bangladeshi job boards, checked on every run:
- **skill.jobs:** each search in `skilljobs.searches` loads its job search page, which carries every matching job (title, company, level, workplace, salary, deadline). Its job API is off limits in its robots.txt, so it isn't used.
- **NextJobz:** each search in `nextjobz.searches`, up to `nextjobz.pages` pages of 10. Its skill tags count towards the fit score, and tell a software QA role from factory QA when the title is vague.

## Global remote jobs
`config.json → global` searches remote SQA jobs, at most every `check_every_hours` (default 6):
- **Himalayas:** two passes. First `himalayas.queries` (built from my CV: Playwright, Jest, API testing, manual testing, regression, UAT…), restricted to jobs open to `himalayas.country` (Bangladesh), up to `pages` × 20 per search. Then `worldwide_queries` (qa, test, sdet…) with no country, up to `worldwide_pages` (60) deep: results are ranked by relevance, so paging stops after `stop_after_weak_pages` (3) pages in a row where under a quarter of the titles are QA roles. Together they find every remote QA job on Himalayas that Bangladesh can apply to. Himalayas often takes postings down early, and their link then goes to its general jobs page. So tracked Himalayas jobs you haven't touched move to the Archive once its searches haven't returned them for `archive_after_days` (default 7, 0 turns this off). Jobs you've saved, applied to or noted are left alone.
- **Jobicy:** `jobicy.tags`, plus the latest jobs in each region of `jobicy.geos` (`apac`).
- **Workable:** `workable.queries` across every company hiring through Workable, limited to jobs open in `workable.country`. Workable lists a remote job once per country it hires in, so this returns exactly the remote roles open to Bangladesh; its hybrid and on-site jobs in Bangladesh go on the Bangladesh board. Then `worldwide_queries` search every remote role (up to `worldwide_pages` × 20 each, with the same relevance cut-off as Himalayas) and keep the ones open to Bangladesh.
- **Remote First Jobs:** every job in its QA category (`remotefirstjobs.categories`), from its public API: a few hundred, 100 a page, 5 pages at most. Its terms ask that each job links back to it, which the job link does. **Off by default:** none of its QA jobs list Bangladesh, Asia or worldwide, and the ones with no location turn out to be limited to the US, Latin America, the Philippines or one European country in their description.
- **RemoteOK**, **Working Nomads**, **We Work Remotely**, **Remotive:** their latest postings.
- **Remote-first companies:** `companies.list` entries with `"board": "global"` (see Company careers pages).
- **LinkedIn:** (off by default: none of its results were open to Bangladesh) a worldwide remote search, up to `linkedin_pages` pages. Its cards show where the employer is, not always who may apply, so only jobs listed as worldwide or in Asia are kept. It's often rate-limited, which makes checks slower.

Most remote jobs are limited to one country or region. Only jobs open worldwide, to Asia/APAC/South Asia, to UTC+6 or to Bangladesh are kept (and jobs that don't say, shown as "Who can apply: not stated"); the rest are dropped. `skip_title` drops Global roles titled Senior / Sr / Lead / Staff / Principal / Architect / Manager, since abroad those usually ask for 5+ years, unless the posting states years within `filters.max_years`; `filters.max_years` (4) applies to the years a posting states. The first global search fills the board with a single summary alert.

## Jobgether matches (uses your account)
Jobgether's [matches page](https://jobgether.com/talent/matches) lists the jobs it matched to your Jobgether profile. It's only shown when you're logged in, so it's read with your session, at most every `jobgether.check_every_hours` (default 6). Two ways to give it your session:
- **Reuse the browser you're logged in with:** on jobgether.com/talent/matches press F12 → Network → reload → click the `matches` request → Request Headers → copy the value of `cookie`, and paste it into Settings → Global remote jobs → Jobgether matches → *Session cookie* (`jobgether.cookie`). It's stored only in `config.json`, which isn't committed. When it expires you get one desktop notification asking for a fresh one.
- **Or log in once in a separate Chrome profile:** *Log in to Jobgether* in the same section (or `py -m jobalert.sources.jobgether --login`), which keeps the session in `jobgether_session/`. Your password isn't saved by this code.
- **What's read:** only the list of offers comes from the matches page. Offers whose title (from the link) passes your filters, up to `max_offers` (default 40), are then read from their public offer pages: title, company, dates, description (for the fit score) and who can apply.
- **Who can apply:** Jobgether names each country's parent regions too ("Europe, EMEA, United Kingdom" is a UK-only role), so the listed countries are used when there are any, and roles spanning four or more continents count as worldwide.
- **Boards:** remote offers open to Bangladesh go on the Global board; hybrid and on-site offers in Bangladesh go on the Bangladesh board; others are dropped.
- If the session expires, the search stops, you get one desktop notification, and Settings says what to do. The cookie and `jobgether_session/` both give access to your Jobgether account; don't share or commit them.

## Company careers pages
`config.json → companies.list` holds careers pages that are checked directly. Saving your profile fills it with the **shared list** in `jobalert/catalog/companies.json`, about 45 Bangladesh tech employers plus remote-first companies (those only when you want remote jobs), marked "Shared list" in the app. Saving again refreshes the shared entries and keeps the ones you paused; a shared company you remove stays out (`companies.removed`). Companies you add yourself are never changed. Each page is checked at most once every `check_every_hours` (default 6), however often the scheduled task runs. Each entry has a `type`:
- `easyjobs`, `lever`, `greenhouse`, `ashby`, `recruitee`, `smartrecruiters`: read from the hiring system's public job feed (reliable). Recruitee also works on a company's own career domain (set `type` yourself there).
- `bjit`: BJIT's own job API.
- `html`: any other careers page. It's scanned for links to individual postings (`/job/…`, `/careers/…`, `/openings/…`). Pages that only load jobs with JavaScript show nothing; the Test button in the UI tells you.

Add `"location": "Dhaka|Bangladesh"` to keep only the Bangladesh roles of a multinational company. Add `"board": "global"` (Edit → Board in the UI) for a remote-first company: its roles go to the **Global remote** board, labelled with who can apply from the posting's location (only roles open to Bangladesh are kept). The shared list includes remote-first companies set up this way (Canonical, GitLab, Wikimedia, OKX, Bybit, Binance, Supabase, PostHog, Zapier, Toptal and others). Big employers' roles are mostly tied to one office or country, so these add few jobs; the remote boards above find most of them. Robots.txt is respected for `html` pages. Postings from company pages count as software companies, so a vague title like "QA Executive" is kept there.

## Phone alerts via Telegram
1. In Telegram, message **@BotFather** → `/newbot` → copy the bot token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id`.
3. In `config.json` set `notify.telegram` → `enabled: true`, `bot_token`, `chat_id`. Run `py -m jobalert test`.

## Email alerts (Gmail)
Create an App Password (Google Account → Security → 2-Step Verification → App passwords), then fill in `notify.email` in `config.json`.

## Tuning the filter
In Bangladesh, "QA" often means garment, pharma or food quality control, so `config.json → filters` works like this:
- `strong_title`: unambiguous software-testing titles are always kept. This covers SQA, QA, QE, SDET and UAT roles (engineer, analyst, lead, tester, automation…), "Software Engineer in Test", "<area> Tester" (mobile, API, performance, functional, game, ETL…), "Test <role>", and tool names (Selenium, Playwright, Cypress, Appium, Katalon, JMeter, WebdriverIO, Robot Framework, ISTQB…).
- `weak_title`: vague titles ("QA Executive", "Quality Engineer", "QC Engineer", "Tester") are kept only on a company careers page, in Bdjobs' IT category, or for tech-looking company names. On the Global board, where remote boards carry every industry ("Pharmacy QA Specialist", "Home Health QA Nurse"), a job is kept only when its description has a software-testing term from `software_text`, unless its title is unmistakable (`software_title`: SDET, SQA, QA Engineer, Software Tester, Backend QA, tool names, Portuguese/Spanish ones like "Analista de Testes"…), or a clear QA title is posted by a company named like a software firm (`software_company`: "… Software", "… Technologies", "… IT"). That also covers titles like "QA Analyst", which on remote boards is often a medical-billing or finance role. The terms: test cases, bugs, regression testing, test automation, manual testing, Selenium, Postman, SDLC… Generic words like "software" or "releases" aren't enough, since healthcare and finance QA ads use them too.
- `exclude`: industry words (garments, pharma, lab, PLC/SCADA, call center…) that drop a job.
- `skip_level`: seniority you don't want (currently manager / head / director / VP), matched in the title. Junior, entry-level and associate roles are kept.
- `max_years` (default 4): jobs asking for more years of experience are skipped. Bdjobs' experience field counts first ("2 to 5 years" counts as 2), otherwise the lowest "N+ years of experience" / "at least N years" in the description, otherwise a level list with no entry or mid level ("Senior", "Senior, Manager"). Jobs that don't say are kept. On each check, tracked jobs you haven't touched that ask for more are moved to the Archive, where you can restore them.

## Fit with your CV
`config.json → fit.terms` scores each job against your profile: every term found in the title, experience or description adds its weight (Playwright +4, TypeScript +3, API testing +2, automation +2, Jest +2, manual/exploratory +1, test planning +1, junior/mid level +1…; Java −2, platform-specific tools −3, "4 years" −1, "5+ years" −2…). The board sorts the jobs you're most likely eligible for first: open to Bangladesh (worldwide, Asia), then ones that don't say who can apply, then ones limited to other countries. Within each, juniors come first (fresher to 1 year, then 2–3 years, then jobs that don't say, then 4 years; from the years stated, or else the level or title: Intern, Junior, Mid-level, Senior), then the widest country lists, then best fit, then highest pay (converted to an approximate USD-per-year figure so taka, dollars, euros and others compare; hover a salary to see it). The toolbar switches to "Highest salary first" or "Newest first" and badges **Strong fit** (6+), **Good fit** (3–5) and **Stack differs** (−2 or less); hover a badge for the terms behind it. Remote boards, company feeds, Jobgether and NextJobz include descriptions or skill tags, so they're scored well; Bdjobs and LinkedIn only give a title, so most of those stay neutral. Scores refresh on each check.

After editing the filters or `jobalert/catalog/roles.json`, run `py -m unittest discover -s tests`. It checks about 140 real-world title variants and look-alikes; add a title to it whenever you find one the filter gets wrong.

## Code layout
| Path | What's in it |
|---|---|
| `jobalert/cli.py`, `check.py` | The command line, and one check: every source, filtered, saved stage by stage, then alerts |
| `jobalert/sources/` | Where jobs come from: `bangladesh.py` (Bdjobs, skill.jobs, NextJobz), `linkedin.py` (public search), `remote.py` (Global board), `companies.py` (careers pages and hiring systems), `discover.py` (finding a company's careers page), `linkedin_browser.py` / `jobgether.py` / `session.py` (logged-in sources) |
| `jobalert/matching.py` | Which jobs you want: title filters per role, experience asked, fit score |
| `jobalert/dedupe.py`, `store.py` | One job tracked once across sources; the SQLite store |
| `jobalert/profile.py`, `catalog/` | Builds your search from your profile; roles, skills, industries, levels and the shared company list as data |
| `jobalert/cv.py`, `ai.py` | Reading a CV; optional Claude suggestions |
| `jobalert/server.py`, `web/ui.html` | The local web app |
| `jobalert/notify.py`, `config.py`, `paths.py`, `net.py`, `text.py`, `salary.py` | Alerts and the report; settings; file locations; HTTP; parsing helpers |
| `tests/` | `py -m unittest discover -s tests` |

To add a company to the shared list or a new role, see [CONTRIBUTING.md](CONTRIBUTING.md).
