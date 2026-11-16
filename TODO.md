# Widen the job search

## 0. Bangladesh only (2026-11-16) ✅
- [x] Removed the Global remote board: Himalayas, Jobicy, RemoteOK, Working Nomads, We Work Remotely, LinkedIn worldwide, and the 19 remote-first companies
- [x] Jobgether now keeps only matches open in Bangladesh
- [x] One-time cleanup: Global jobs you saved / applied to / noted moved to the main list, the rest deleted (backup: `jobs.before-global-removal.db`)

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
