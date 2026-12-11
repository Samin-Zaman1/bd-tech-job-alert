"""Remote jobs anywhere (the Global board). Each source records who may apply, because most
"remote" jobs are remote within one country or region; only jobs open to Bangladesh are kept."""

import datetime as dt
import email.utils
import html
import json
import logging
import re
import time

from jobalert.dedupe import company_key, title_key
from jobalert.matching import is_match
from jobalert.net import http_get
from jobalert.salary import salary_text
from jobalert.sources.linkedin import fetch_linkedin_global
from jobalert.store import meta_get, meta_set
from jobalert.text import NOT_STATED, clean, countries_label, eligibility, epoch_iso, html_field, short_hash

log = logging.getLogger(__name__)


def remote_job(source, key, title, company, url, restriction, posted="", deadline="", salary="", experience="",
                text=""):
    # text: the job description, used only to score fit and read the years asked (not stored)
    label, open_to_bd = eligibility(restriction)
    return {"id": f"{source.lower()}:{key}", "source": source, "title": clean(title), "company": clean(company),
            "location": label, "url": url, "posted": posted or "", "deadline": deadline or "",
            "salary": salary or "", "experience": experience or "", "tech": True, "text": clean(text)[:8000],
            "region": "global", "work_mode": "remote", "eligibility": label, "open_to_bd": open_to_bd}


def relevant_pages(cfg, opts, pages, titles_of):
    """Wraps a ranked, paged search: yields each page's results and stops after
    opts.stop_after_weak_pages (default 3) pages in a row where under a quarter of the titles pass
    your filters. Broad searches ("qa", "test") are ranked by relevance, so by then they've drifted
    into other work."""
    weak = 0
    for rows in pages:
        yield rows
        titles = titles_of(rows)
        hits = sum(is_match(cfg, {"title": t, "company": "", "tech": True}) for t in titles)
        weak = weak + 1 if hits * 4 < len(titles) else 0
        if weak >= opts.get("stop_after_weak_pages", 3):
            break


def fetch_himalayas(cfg):
    """Two passes. First `queries` with country= (Himalayas then returns only jobs a resident of that
    country may apply to, so those count as open to Bangladesh). Then `worldwide_queries` with no
    country, paged up to `worldwide_pages` deep until the results stop being QA roles: every remote QA
    job, labelled with who may apply."""
    h = cfg["global"].get("himalayas") or {}

    def search(q, where, max_pages):
        for page in range(1, max_pages + 1):
            try:
                data = json.loads(http_get("https://himalayas.app/jobs/api/search", {"q": q, "page": page, **where}, retries=2))
            except Exception as exc:
                log.warning("Himalayas %r page %d skipped: %s", q, page, exc)
                return
            jobs = data.get("jobs") or []
            yield jobs
            time.sleep(h.get("delay_seconds", 2))  # Himalayas answers 429 to quick bursts
            if not jobs or page * data.get("limit", 20) >= data.get("totalCount", 0):
                return

    passes = []
    if h.get("country"):
        passes += [(q, {"country": h["country"]}, h.get("pages", 2), True)
                   for q in h.get("queries") or ["qa engineer", "sdet", "test automation", "software tester"]]
    passes += [(q, {}, h.get("worldwide_pages", 60), False) for q in h.get("worldwide_queries") or []]
    seen = set()
    for q, where, max_pages, open_here in passes:
        for jobs in relevant_pages(cfg, h, search(q, where, max_pages), lambda rows: [j["title"] for j in rows]):
            for j in jobs:
                if j["guid"] in seen:
                    continue
                seen.add(j["guid"])
                job = remote_job(
                    "Himalayas", short_hash(j["guid"]), j["title"], j.get("companyName"),
                    j.get("applicationLink") or j["guid"], ", ".join(j.get("locationRestrictions") or []),
                    epoch_iso(j.get("pubDate")), epoch_iso(j.get("expiryDate"))[:10],
                    salary_text(j.get("minSalary"), j.get("maxSalary"), j.get("currency"), j.get("salaryPeriod")),
                    ", ".join(j.get("seniority") or []), j.get("description") or j.get("excerpt"))
                # Himalayas' country filter says a Bangladesh resident may apply, but it also returns jobs
                # whose own country list leaves Bangladesh out ("United States"); the list wins then.
                if open_here and not j.get("locationRestrictions"):
                    job["open_to_bd"] = 1
                yield job


def fetch_jobicy(cfg):
    jc = cfg["global"].get("jobicy") or {}
    # Each tag is searched everywhere, plus the latest jobs in each region of `geos` (e.g. "apac").
    searches = [{"tag": t} for t in jc.get("tags") or ["qa engineer", "test automation"]]
    searches += [{"geo": g} for g in jc.get("geos") or []]
    for params in searches:
        try:
            data = json.loads(http_get("https://jobicy.com/api/v2/remote-jobs", {"count": 100, **params}, retries=2))
        except Exception as exc:
            log.warning("Jobicy %r skipped: %s", params, exc)
            continue
        for j in data.get("jobs") or []:
            yield remote_job("Jobicy", j["id"], html.unescape(j["jobTitle"]), j.get("companyName"), j["url"],
                              j.get("jobGeo"), (j.get("pubDate") or "").replace(" ", "T"),
                              salary=salary_text(j.get("annualSalaryMin"), j.get("annualSalaryMax"), j.get("salaryCurrency"), "year"),
                              experience=j.get("jobLevel"), text=j.get("jobDescription") or j.get("jobExcerpt"))
        time.sleep(1)


def fetch_workingnomads(cfg):
    for j in json.loads(http_get("https://www.workingnomads.com/api/exposed_jobs/", retries=2)):
        yield remote_job("WorkingNomads", short_hash(j["url"]), j["title"],
                          j.get("company_name"), j["url"], j.get("location"), j.get("pub_date"),
                          text=f"{j.get('tags') or ''} {j.get('description') or ''}")


def fetch_weworkremotely(cfg):
    body = http_get("https://weworkremotely.com/remote-jobs.rss", retries=2)
    for item in re.findall(r"<item>(.*?)</item>", body, re.S):
        field = lambda tag: html.unescape(html_field(rf"<{tag}>(.*?)</{tag}>", item))
        company, _, title = field("title").partition(": ")
        url = field("link") or field("guid")
        if not title or not url:
            continue
        posted = field("pubDate")
        try:
            posted = email.utils.parsedate_to_datetime(posted).isoformat(timespec="seconds")
        except (TypeError, ValueError):
            pass
        yield remote_job("WeWorkRemotely", short_hash(url), title, company, url,
                          field("region") or field("country"), posted, text=field("description"))


def fetch_remoteok(cfg):
    # One request for the latest postings; RemoteOK asks API users to link back to it, which the job URL does.
    rows = json.loads(http_get("https://remoteok.com/api", retries=2))
    for j in rows:
        if isinstance(j, dict) and j.get("position"):
            yield remote_job("RemoteOK", j["id"], j["position"], j.get("company"), j.get("url") or f"https://remoteok.com/l/{j['id']}",
                              j.get("location"), j.get("date"), salary=salary_text(j.get("salary_min"), j.get("salary_max"), "USD", "year"),
                              text=f"{' '.join(j.get('tags') or [])} {j.get('description') or ''}")


def fetch_remotive(cfg):
    # Remotive's public API returns only its latest few postings (whatever the search), so one request.
    data = json.loads(http_get("https://remotive.com/api/remote-jobs", retries=2))
    for j in data.get("jobs") or []:
        yield remote_job("Remotive", j["id"], j["title"], j.get("company_name"), j["url"],
                          j.get("candidate_required_location"), j.get("publication_date"), salary=j.get("salary") or "",
                          text=f"{' '.join(j.get('tags') or [])} {j.get('description') or ''}")


WORKABLE_API = "https://jobs.workable.com/api/v1/jobs"


def fetch_workable(cfg):
    """Workable's job search, limited to jobs open in Bangladesh (global.workable.country). A remote
    job is listed once per country it hires in, so this returns exactly the remote roles a Bangladesh
    resident may take; those go on the Global board, hybrid and on-site ones on the Bangladesh board."""
    w = cfg["global"].get("workable") or {}
    country = w.get("country", "Bangladesh")
    seen = set()
    for q in w.get("queries") or ["qa", "tester", "software testing", "test automation", "quality assurance"]:
        token = None
        for _ in range(w.get("pages", 2)):
            try:
                data = json.loads(http_get(WORKABLE_API, {"query": q, "location": country,
                                                          **({"pageToken": token} if token else {})},
                                           headers={"Accept": "application/json"}, retries=2))
            except Exception as exc:
                log.warning("Workable %r skipped: %s", q, exc)
                break
            for j in data.get("jobs") or []:
                company = (j.get("company") or {}).get("title") or ""
                key = (company_key(company), title_key(j["title"]))  # one copy per city it's listed in
                if key in seen:
                    continue
                seen.add(key)
                text = " ".join(j.get(k) or "" for k in ("description", "requirementsSection"))
                if j.get("workplace") == "remote":
                    yield remote_job("Workable", j["id"], j["title"], company, j["url"], country,
                                      (j.get("created") or "")[:19], experience=j.get("employmentType") or "",
                                      text=text)
                else:
                    loc = j.get("location") or {}
                    yield {"id": f"workable:{j['id']}", "source": "Workable", "title": clean(j["title"]),
                           "company": clean(company), "url": j["url"], "posted": (j.get("created") or "")[:19],
                           "location": ", ".join(x for x in (loc.get("city"), loc.get("countryName")) if x),
                           "deadline": "", "salary": "", "experience": "", "text": clean(text)[:8000],
                           "work_mode": "hybrid" if j.get("workplace") == "hybrid" else "onsite"}
            token = data.get("nextPageToken")
            time.sleep(1)
            if not token:
                break
    yield from _workable_worldwide(cfg, w, seen)


def _workable_worldwide(cfg, w, seen):
    """Remote Workable jobs anywhere (global.workable.worldwide_queries), skipping the ones the
    Bangladesh search already returned (`seen`). Workable lists a remote job once per country it hires
    in, so the copies are gathered into one job whose eligibility names those countries."""
    found = {}  # (company key, title key) -> [job, countries]
    for q in w.get("worldwide_queries") or []:
        def pages(q=q):
            token = None
            for _ in range(w.get("worldwide_pages", 15)):
                try:
                    data = json.loads(http_get(WORKABLE_API, {"query": q, "workplace": "remote",
                                                              **({"pageToken": token} if token else {})},
                                               headers={"Accept": "application/json"}, retries=2))
                except Exception as exc:
                    log.warning("Workable worldwide %r skipped: %s", q, exc)
                    return
                yield data.get("jobs") or []
                token = data.get("nextPageToken")
                time.sleep(1)
                if not token:
                    return
        for jobs in relevant_pages(cfg, w, pages(), lambda rows: [j["title"] for j in rows]):
            for j in jobs:
                if j.get("workplace") != "remote":
                    continue
                company = (j.get("company") or {}).get("title") or ""
                key = (company_key(company), title_key(j["title"]))
                if key in seen:
                    continue
                entry = found.setdefault(key, [j, []])
                entry[1].append((j.get("location") or {}).get("countryName") or "")
    for j, countries in found.values():
        company = (j.get("company") or {}).get("title") or ""
        text = " ".join(j.get(k) or "" for k in ("description", "requirementsSection"))
        yield remote_job("Workable", j["id"], j["title"], company, j["url"], countries_label(countries) or NOT_STATED,
                          (j.get("created") or "")[:19], experience=j.get("employmentType") or "", text=text)


REMOTEFIRSTJOBS_API = "https://remotefirstjobs.com/api/search-jobs"


def fetch_remotefirstjobs(cfg):
    """Remote First Jobs' free public API (https://remotefirstjobs.com/remote-jobs-api; its robots.txt
    keeps crawlers off /api/, but that page invites API use): every job in its QA category
    (global.remotefirstjobs.categories), 100 a page, 5 pages at most. Its terms ask users to link to
    the job on Remote First Jobs, which the job's link does. A job listing no locations is labelled
    "Not stated"."""
    r = cfg["global"].get("remotefirstjobs") or {}
    for category in r.get("categories") or ["qa"]:
        for page in range(r.get("pages", 5)):
            try:
                data = json.loads(http_get(REMOTEFIRSTJOBS_API, {"category": category, "page": page},
                                           headers={"Accept": "application/json"}, retries=2))
            except Exception as exc:
                log.warning("Remote First Jobs %r page %d skipped: %s", category, page, exc)
                break
            jobs = data.get("jobs") or []
            for j in jobs:
                where = ", ".join(re.sub(r"^In\s+", "", x) for x in j.get("locations") or [])
                yield remote_job("RemoteFirstJobs", j["id"], j["title"], j.get("company_name"), j["url"],
                                  where or NOT_STATED, j.get("published_at"),
                                  salary=salary_text(j.get("salary_min"), j.get("salary_max"), "USD", "year"),
                                  experience=j.get("seniority") or "", text=j.get("description"))
            if len(jobs) < 100:
                break
            time.sleep(1)


# LinkedIn last: its rate-limit back-offs can take minutes, so the fast feeds finish first.
GLOBAL_SOURCES = {"himalayas": fetch_himalayas, "jobicy": fetch_jobicy, "remoteok": fetch_remoteok,
                  "workingnomads": fetch_workingnomads, "weworkremotely": fetch_weworkremotely,
                  "remotive": fetch_remotive, "workable": fetch_workable, "remotefirstjobs": fetch_remotefirstjobs,
                  "linkedin": fetch_linkedin_global}


def fetch_global(cfg, con, force=False):
    """Global remote jobs, at most every global.check_every_hours. Returns (jobs, first_time)."""
    g = cfg.get("global") or {}
    prev = meta_get(con, "global", {})
    due_before = dt.datetime.now() - dt.timedelta(hours=g.get("check_every_hours", 6))
    if not force and prev.get("checked") and dt.datetime.fromisoformat(prev["checked"]) > due_before:
        return [], False
    state = {"checked": dt.datetime.now().isoformat(timespec="seconds"), "sources": {}}
    found = []
    for name, fetch in GLOBAL_SOURCES.items():
        if not (g.get(name) or {}).get("enabled", True):
            continue
        try:
            jobs = [j for j in fetch(cfg) if is_match(cfg, j)]
            remote = [j for j in jobs if j.get("region") == "global"]
            open_jobs = [j for j in remote if j["open_to_bd"]]
            found.extend(j for j in jobs if j.get("region") != "global" or j["open_to_bd"])
            state["sources"][name] = {"found": len(remote), "open_to_bd": len(open_jobs)}
            log.info("global %s: %d matching jobs (%d open to Bangladesh)", name, len(jobs), len(open_jobs))
        except Exception as exc:
            state["sources"][name] = {"error": str(exc)[:200]}
            log.exception("Global source %s failed", name)
    meta_set(con, "global", state)
    return found, not prev
