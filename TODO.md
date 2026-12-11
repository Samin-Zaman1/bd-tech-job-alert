# Widen the job search

## 0. Bangladesh only (2026-11-16) ✅
- [x] Removed the Global remote board: Himalayas, Jobicy, RemoteOK, Working Nomads, We Work Remotely, LinkedIn worldwide, and the 19 remote-first companies
- [x] Jobgether now keeps only matches open in Bangladesh
- [x] One-time cleanup: Global jobs you saved / applied to / noted moved to the main list, the rest deleted (backup: `jobs.before-global-removal.db`)

## 0b. Global remote board back, wider (2026-11-25) ✅
- [x] Restored the Global board (Himalayas, Jobicy, RemoteOK, Working Nomads, We Work Remotely, remote-first companies, Jobgether remote matches) and its old jobs and statuses from `jobs.before-global-removal.db`
- [x] New sources: Workable (jobs open in Bangladesh), Remotive
- [x] Searches built from the CV: Playwright, Jest, manual testing, API testing, regression, UAT, test analyst, junior QA…
- [x] "Who can apply" also accepts International, South Asia, Asia-Pacific, UTC+6
- [x] 1–4 years: `max_years` 4, plus `global.skip_title` drops Senior / Lead / Staff / Principal titles on the Global board only
- [x] Fit terms: Jest/Vitest, manual/exploratory, test planning, junior/mid level
- [x] Probed ~95 more Greenhouse/Ashby/Lever boards (Okta, Stripe, Coinbase, Datadog…): their QA roles are office- or country-bound, none added

## 0c. Every remote SQA job, not just ones open to Bangladesh (2026-11-29)
- [x] `global.only_open_to_bd` off: restricted roles are kept and labelled ("Only United States"); jobs that don't say show "Not stated" and count as open. Alerts still only for roles open to Bangladesh (`notify_restricted`)
- [x] Himalayas: worldwide pass over broad searches (qa, test, sdet…), paged until results stop being QA
- [x] Workable: worldwide remote pass; per-country copies merged into one job naming its countries
- [x] New source: Remote First Jobs, formerly JobsCollider (its published free API, QA category, ~375 jobs)
- [x] LinkedIn worldwide remote search turned on
- [x] Weak titles on the Global board need software words in the description (`filters.software_text`); penetration testing, pharmacy, nursing, transcription… excluded
- [x] UI: Global board defaults to "All remote", new "Other countries only" filter, per-source found / open counts
- [x] Probed and skipped: DailyRemote (hides the company unless you pay, so jobs can't be told apart), Jobspresso (robots.txt), Arbeitnow (almost all on-site in Europe), The Muse (403), RemoteOK/Remotive search (return only latest), more BD boards (careerjet, bikroy, shomvob, bdjobstoday, jobmedia: no SQA listings or offline)
- [x] LinkedIn jobs: 15 single-keyword searches on top of the combined one, 4 per check in turn; slower, randomized paging (15 s+)
- [x] LinkedIn hiring posts: 15 searches (dropped three that never matched), 10 scrolls each instead of 4
- [x] LinkedIn single-keyword Bangladesh searches: tried 4 per run; they found the same ~10 jobs as the combined search, so LinkedIn simply has few BD SQA listings. Kept (cheap, rotating), but more BD volume has to come from hiring posts and company pages.
- [x] Software-company names and Portuguese/Spanish testing titles count as software signals on the Global board (restored 16 jobs the stricter filter had archived).
- [x] Global filters for United States and Canada or Australia; default sort is most eligible first (salary is an option)
- [x] Himalayas' Bangladesh search returns some US-only jobs; their own country list now wins (12 were wrongly marked open). Long country lists read "+N more" instead of being cut off, and each check refreshes open-to-Bangladesh
- [x] Experience filter (fresher–1 / 2–3 / 4+ / not stated) on both boards; juniors first within each eligibility group
- [ ] Decide on on-site / hybrid jobs abroad (only with visa or relocation?)

## 0d. Only jobs you can apply to (2026-12-02) ✅
- [x] The 777 jobs limited to other countries were too many to track: deleted (none were saved, applied to or noted; backup: `jobs.before-restricted-removal.db`)
- [x] Roles limited to other countries are always dropped again; the `only_open_to_bd` / `notify_restricted` settings are gone
- [x] UI: the Global board's All remote / Open to Bangladesh / United States / Canada or Australia / Other countries filters removed
- [x] No check had saved since 2026-11-29: the scheduled task's 45-minute limit killed every run before its single save at the end. Each stage now saves as it finishes; limit raised to 2 hours
- [x] LinkedIn worldwide search off (52 jobs, 0 open to Bangladesh)
- [x] Remote First Jobs off and its 23 jobs deleted: of 360 QA jobs none were open to Bangladesh; the 124 with no location were restricted in their description (US-only, LatAm, Philippines, one EU country)

## 0e. LinkedIn job search, logged in (2026-12-06)
- [x] The public search reaches ~10 Bangladesh SQA jobs; logged in, "SQA" alone returns 80 for the past month
- [x] New source `linkedin_jobs`: 27 keywords, 3 per check in turn (all keywords returned the same ~7 Bangladesh QA jobs), up to 100 results each, same session and pacing as hiring posts
- [x] LinkedIn's new job search ignores a typed location (it showed Amsterdam): searches pass Bangladesh's geoId
- [ ] Check LinkedIn's job-search location on the account (it defaults to Amsterdam)
- [ ] After a few runs: drop keywords that never find anything new

## 1b. More Bangladeshi companies
- [x] Confirmed Bdjobs + LinkedIn already search every employer (Bdjobs just has few SQA posts: "SQA" = 3 results)
- [x] Probed ~110 BD employers on Greenhouse/Lever/Ashby/Workable/SmartRecruiters → none new (only Field Nation, already watched)
- [x] Probed ~45 BD careers pages → only Pridesys IT readable (added); the rest 404, JavaScript-only, or block crawlers
- [x] Looked up careers pages for big SQA employers (Enosis, SELISE, Therap, Tiger IT, Craftsmen, REVE, LeadSoft, Samsung R&D): none publish readable openings; they hire via LinkedIn / Bdjobs, which are already covered
- [x] skill.jobs and NextJobz added as sources (read from their public search pages; skill.jobs' API is disallowed by robots.txt)

## 2. Search deeper on existing sources
- [x] `linkedin.max_pages`: not needed: Bangladesh results run out at ~7 pages; the early stop was the real limit
- [x] More LinkedIn keywords (QA Engineer, QA Analyst, Test Analyst, Engineer in Test, Manual Testing, Postman…)
- [x] More LinkedIn hiring-post searches (Chittagong, "looking for SQA engineer", junior SQA, QA automation)

## 3. Related job titles
- [x] Software Engineer in Test, Test Developer, Quality Engineer, Automation Engineer, QA Analyst added to the searches (the filters already accepted them)
- [x] Test titles added to `test_filters.py`
- [ ] Decide on Support/Implementation Engineer and Technical Writer (different career direction)

## 4. Relax own filters
- [x] "associate" isn't in `filters.skip_level`
- [x] `filters.max_years` 3 → 4, with a "4 years asked" −1 fit term so those rank a little lower
- [x] Lead roles stay visible but rank lower

## Wrap-up
- [x] Update README
- [ ] Run a full check and review the board
