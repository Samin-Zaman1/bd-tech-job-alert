# BD Tech Job Alert

A job alert for tech jobs in Bangladesh that runs on your own computer. Tell it what you do: pick your roles, or give it your CV. It then searches Bdjobs, LinkedIn, smaller Bangladeshi job boards, company careers pages and remote job boards twice a day, keeps the jobs that fit, and tells you about new ones.

It works for 16 tech roles, from Software QA, Frontend, Backend and Mobile to DevOps, Data, ML/AI, UI/UX, Product, Business Analysis, IT Support, Cybersecurity and Game Development. Everything stays on your computer: your CV, your settings and the jobs it finds.

## What it does
- **Builds your search from your profile.** Your roles, level, skills, cities and industries become the keywords for every site, title filters, a fit score and LinkedIn searches. A CV is optional: if you add one (PDF, Word or text), it reads your skills, years of experience and likely roles.
- **Searches many sources:**
  - Bangladesh job boards: Bdjobs, LinkedIn, skill.jobs and NextJobz.
  - The careers pages of 46 Bangladeshi tech companies, plus any company you add.
  - Remote boards (Himalayas, Workable, Jobicy, RemoteOK, Working Nomads, We Work Remotely, Remotive) and 19 remote-first companies.
  - Optionally, with your own logins: LinkedIn hiring posts, LinkedIn's full job search and your Jobgether matches.
- **Drops jobs that only look right.** In Bangladesh "QA" is often garment quality control, and "Designer" is often fashion. Each role has filters for its real titles and the look-alikes, tested against hundreds of real job titles.
- **Keeps remote jobs only if you can apply from Bangladesh.** Jobs open worldwide, to Asia/APAC, to UTC+6 or to Bangladesh are kept. Jobs limited to other countries are dropped.
- **Shows each job once.** It is shown once even when it is posted on several sites or reposted.
- **Ranks jobs by fit.** Jobs that use your skills at your level come first.
- **Tracks your applications.** Inbox, Saved for later, Applied (with a nudge to follow up after a week), notes, and an Archive.
- **Alerts you about new jobs.** Alerts come as a desktop notification, a Telegram message or an email.

## Get it (Windows 10 and 11)
1. Download **BD-Tech-Job-Alert-Setup-&lt;version&gt;.exe** from the [Releases page](../../releases/latest).
2. Run it. Windows may say *"Windows protected your PC"*, because the installer isn't signed by a paid certificate: click **More info** → **Run anyway**. It installs just for you, with no administrator rights needed.
3. Keep **Check for new jobs in the background at 9 AM and 9 PM** ticked, and finish. The app opens in your browser.
4. Fill in **Profile** and click **Save**, then **Check now**. The first check takes a while, because LinkedIn has to be searched slowly. After that, new jobs arrive on their own.

Open the app again any time from the Start menu (**BD Tech Job Alert**). It stops by itself about 10 minutes after you close its browser tab. The background checks run whether it's open or not.

To uninstall, use Windows Settings → Apps. Your jobs and settings stay in `%LOCALAPPDATA%\BD Tech Job Alert`; delete that folder to remove them too.

## The app
- **Profile:** what you're looking for.
  - **CV (optional):** add it and the app fills in your skills, years and level, and suggests roles. The CV is read on your computer and not stored.
  - **Your search:** pick one or more roles, your level, the most years of experience a job may ask, your cities, any industries you prefer, and whether you want remote jobs.
  - **Your own keywords:** add any, or block ones you don't want.
  - **Save:** the preview shows the search it will build, and Save builds it. Saving again rebuilds the search. Your notification settings, your own companies and your logins are kept.
- **Jobs:** two boards, **Bangladesh** and **Global remote**.
  - **Filters:** search, then filter by status, source, work arrangement (Remote / Hybrid / On-site) and experience asked.
  - **Sorting:** the jobs you're most likely eligible for come first, then the best fit. You can sort by salary or newest instead.
  - **Tracking:** mark jobs **Saved for later** or **Applied**, add notes, and archive what you're done with.
  - **Delete forever:** a deleted job doesn't come back, even if it's still online.
- **Companies:** the careers pages checked directly.
  - **Find:** type a company's name or website and click **Find**. The app looks for its careers page on the hiring systems companies use (Lever, Greenhouse, Ashby, SmartRecruiters, Recruitee, easy.jobs) and on its own website, and shows each page with its current openings. Click **Add** to keep one.
  - **Manage:** **Test** shows every posting a page has and which ones your filters keep. You can also pause or remove any company.
- **Settings:** sources on or off, notification channels, logins for the optional sources, and an optional Claude API key. There is also a "would this title be kept?" tester.
- **Schedule & log:** turn the scheduled checks on or off, change how often they run, and read the log.

## Sources
| Source | What it searches | Account | On by default |
|---|---|---|---|
| Bdjobs | Your keywords, in Bdjobs' own search | No | Yes |
| LinkedIn jobs | LinkedIn's public job search for Bangladesh, a few pages per check, slowly (it limits requests) | No | Yes |
| skill.jobs, NextJobz | Smaller Bangladeshi boards | No | Yes |
| Company careers pages | The shared list plus your own, each at most once a day | No | Yes |
| Remote boards | Himalayas, Workable, Jobicy, RemoteOK, Working Nomads, We Work Remotely, Remotive and remote-first companies, keeping jobs open to Bangladesh | No | Yes, if you want remote jobs |
| LinkedIn hiring posts | "We're hiring…" posts from the past week | Yes | No |
| LinkedIn job search, logged in | Every LinkedIn result in Bangladesh (the public search stops at about 10 per search) | Yes | No |
| Jobgether matches | The jobs Jobgether matched to your Jobgether profile | Yes | No |

### Sources that use your own account
LinkedIn's User Agreement doesn't allow automated access, and LinkedIn can restrict accounts that use it. The LinkedIn and Jobgether sources are therefore off by default, and they are your choice to turn on, at your own risk. When on, they run slowly:
- **Pace:** a few searches every few hours, scrolling at reading speed.
- **Their own Chrome window:** they open a separate Chrome profile kept in your data folder (`linkedin_session`, `jobgether_session`). You sign in there yourself.
- **Your password:** it is never read or stored.
- **Security checks:** at a security check or logout, they stop and ask you to log in again.

They need Google Chrome. Turn them on and log in under **Settings**. Those session folders give access to your accounts: never share them.

## Alerts
- **Desktop:** on by default.
- **Telegram:**
  1. Message **@BotFather** → `/newbot` and copy the bot token.
  2. Send your new bot any message, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id`.
  3. Enter both under Settings → Notifications.
- **Email (Gmail):** create an App Password (Google Account → Security → 2-Step Verification → App passwords) and enter it under Settings → Notifications.

Click **Send test** (Settings → Notifications) to check them. The first check fills your board with a single summary alert instead of one alert per job.

## Your data
Everything personal is in your data folder: `%LOCALAPPDATA%\BD Tech Job Alert` for the installed app, the repository folder when you run it from source, or the folder named by the `JOBALERT_HOME` environment variable:
- `config.json`: your profile, settings and secrets.
- `jobs.db`: the jobs it found, and your statuses and notes.
- `jobs.html`: a report of tracked jobs.
- `jobalert.log`: what each check did.
- The login folders above.

Nothing is sent anywhere except the searches themselves. If you add a Claude API key, the AI suggestions send your CV text to Anthropic's API, and only when you click **Get suggestions** on the Profile page.

## How the matching works
- **Title filters:** each role in [`jobalert/catalog/roles.json`](jobalert/catalog/roles.json) has three lists:
  - *strong* titles are kept anywhere ("React Developer", "SQA Engineer").
  - *weak* titles are kept only at a tech company, in Bdjobs' IT category or on a careers page ("Web Developer", "QA Executive").
  - *exclude* words drop look-alikes ("Business Developer", "Fashion Designer", garments, pharma).

  On remote boards, which carry every industry, a vague title also needs tech words in the description.
- **Level:** your level sets the most years a job may ask and the titles to skip (for example Manager or Head for a junior). Postings that don't say are kept.
- **Fit score:** your skills found in a posting add to its score, and skills of your role that you don't have subtract a little. "5+ years" subtracts too. The board marks **Strong fit**, **Good fit** and **Stack differs**. Postings with a description (remote boards, company feeds) are scored best. Bdjobs and LinkedIn give only a title.
- **Duplicates:** jobs are matched by company and title. Tags like "(Remote)", company suffixes like "Ltd" and punctuation are ignored.

The searches are rebuilt each time you save your profile, so edit the profile rather than the generated keywords. Power users can still edit `config.json` by hand.

## Run it from source
For developers, or to use the newest code before a release. Needs Python 3.10 or newer.
```
py -m pip install -r requirements.txt     # optional: PDF CVs, logged-in sources, AI suggestions
py -m jobalert                            # open the app (or double-click ui.cmd)
py -m jobalert schedule install           # optional: check at 9 AM and 9 PM
```
The installed app takes the same commands: `"BD Tech Job Alert.exe" check`.

| Command | What it does |
|---|---|
| `py -m jobalert` | Open the app (`ui --port 8765 --no-browser` to change how) |
| `py -m jobalert check` | Check now and send alerts for new jobs (what the scheduled task runs) |
| `py -m jobalert check --all` | Same, and also check company pages and logged-in sources that aren't due yet |
| `py -m jobalert check --dry-run` | Search and print what matches, without saving anything or sending alerts |
| `py -m jobalert list` | List the tracked jobs, newest first |
| `py -m jobalert test` | Send a test alert through every channel that's on |
| `py -m jobalert login linkedin` / `login jobgether` | Sign in for a logged-in source, in its own Chrome window |
| `py -m jobalert schedule install [--every 720] [--first 09:00]` | Schedule the checks; also `status`, `pause`, `resume`, `remove` |
| `py -m jobalert.cv MyCV.pdf` | Show what the app reads from a CV: skills, years, level, roles that fit |
| `py -m jobalert.profile --roles frontend backend --level mid --skills react laravel` | Print the search a profile would build |
| `py -m jobalert.sources.discover "Company name or website"` | Find a company's careers page, with its current postings |
| `py -m unittest discover -s tests` | Run the tests |

### Building the installer
`packaging\build.ps1` builds the app with PyInstaller and the installer with Inno Setup (both listed at the top of the script). It writes `dist\BD-Tech-Job-Alert-Setup-<version>.exe`. GitHub builds it too ([`.github/workflows/installer.yml`](.github/workflows/installer.yml)): push a tag like `v2.0.0` and the installer is attached to that release.

## Code layout
Python's standard library, SQLite, and a single-page HTML app served on localhost. `pypdf`, `playwright` and `anthropic` are optional when you run from source; the installer includes them.

| Path | What's in it |
|---|---|
| `jobalert/cli.py`, `check.py` | The command line, and one check: every source, filtered, saved stage by stage, then alerts |
| `jobalert/sources/` | Where jobs come from: `bangladesh.py` (Bdjobs, skill.jobs, NextJobz), `linkedin.py` (public search), `remote.py` (remote boards), `companies.py` (careers pages and hiring systems), `discover.py` (finding a careers page), `linkedin_browser.py` / `jobgether.py` / `session.py` (logged-in sources) |
| `jobalert/profile.py`, `catalog/` | Builds your search from your profile. The roles, skills, industries, levels and shared company list are JSON files |
| `jobalert/matching.py` | Which jobs you want: title filters per role, experience asked, fit score |
| `jobalert/dedupe.py`, `store.py` | One job tracked once across sources; the SQLite store |
| `jobalert/cv.py`, `ai.py` | Reading a CV; the optional Claude suggestions |
| `jobalert/server.py`, `web/ui.html` | The local web app |
| `jobalert/schedule.py` | The background checks (a Windows scheduled task) |
| `jobalert/notify.py`, `config.py`, `paths.py`, `net.py`, `text.py`, `salary.py` | Alerts and the report; settings; file locations; HTTP; parsing helpers |
| `tests/` | Offline tests: title filters for every role, CV reading, company discovery, duplicates |
| `packaging/` | The Windows app and installer: `build.ps1`, `installer.iss`, `launcher.py` |

## Contributing
The easiest way to help is to add a company that hires tech people in Bangladesh, or to fix a job title a role gets wrong. Neither needs any Python. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License
Public domain ([The Unlicense](LICENSE)): use it, change it, share it, sell it, with no permission or credit needed.

## Why I built it
I built this for my own SQA job search in Bangladesh, which was slow and noisy by hand:
- **Openings were scattered.** Some were only on Bdjobs or LinkedIn, some only on a company's own careers page, and some only in "We're hiring" posts.
- **Most "QA" jobs weren't software jobs.**
- **Most remote jobs weren't open to Bangladesh.**
- **I kept seeing the same job twice.**

Once it worked for me, I turned it into a tool anyone looking for a tech job in Bangladesh can set up for their own role.
