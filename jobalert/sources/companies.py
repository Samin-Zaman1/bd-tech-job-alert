"""Company careers pages. Each entry in config companies.list has a name, url and type: a hosted
hiring system with a public JSON feed (easyjobs, lever, greenhouse, ashby, recruitee,
smartrecruiters, bjit) or "html" for a plain careers page."""

import datetime as dt
import html
import json
import logging
import re
import time
import urllib.parse
import urllib.request

from jobalert.matching import is_match
from jobalert.net import http_get, robots_ok
from jobalert.text import clean, eligibility, guess_mode, ms_to_iso, url_slug

log = logging.getLogger(__name__)


def company_job(c, key, title, url, location="", posted="", deadline="", mode=None, text=""):
    mode = {"on-site": "onsite", "on_site": "onsite", "office": "onsite"}.get((mode or "").lower(), (mode or "").lower())
    return {"id": f"company:{key}", "source": "Company site", "title": clean(title),
            "company": c["name"], "location": location or "", "url": url, "posted": posted or "",
            "deadline": deadline or "", "salary": "", "experience": "", "tech": True, "text": clean(text)[:8000],
            "work_mode": mode if mode in ("remote", "hybrid", "onsite") else guess_mode(title, location)}


def global_company_jobs(cfg, c, jobs):
    """For a company on the Global board (board: "global"): label who may apply from each posting's
    location, and keep only roles open to Bangladesh."""
    if c.get("board") != "global":
        return jobs
    out = []
    for j in jobs:
        label, open_to_bd = eligibility(j["location"])
        if open_to_bd:
            out.append({**j, "region": "global", "work_mode": "remote", "eligibility": label, "open_to_bd": open_to_bd})
    return out


def fetch_easyjobs(c):
    host = urllib.parse.urlsplit(c["url"]).hostname
    data = json.loads(http_get(f"https://{host}/api/career/home", retries=2, headers={
        "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}))["data"]
    for j in data["jobs"]:
        addr = j.get("address") or {}
        loc = ", ".join(x["name"] for x in (addr.get("state"), addr.get("country")) if x)
        yield company_job(c, f"easyjobs:{j['id']}", j["title"], f"https://{host}/{j['slug']}",
                           loc, deadline=j.get("expire_at"),
                           mode="remote" if (j.get("meta") or {}).get("is_remote") else None)


def fetch_lever(c):
    for j in json.loads(http_get(f"https://api.lever.co/v0/postings/{url_slug(c['url'])}", {"mode": "json"}, retries=2)):
        yield company_job(c, f"lever:{j['id']}", j["text"], j["hostedUrl"],
                           (j.get("categories") or {}).get("location"), ms_to_iso(j.get("createdAt")),
                           mode=j.get("workplaceType"),
                           text=f"{j.get('descriptionPlain') or ''} {j.get('additionalPlain') or ''}")


def fetch_greenhouse(c):
    board = json.loads(http_get(f"https://boards-api.greenhouse.io/v1/boards/{url_slug(c['url'])}/jobs",
                                {"content": "true"}, retries=2))
    for j in board["jobs"]:
        yield company_job(c, f"greenhouse:{j['id']}", j["title"], j["absolute_url"],
                           (j.get("location") or {}).get("name"), j.get("updated_at"),
                           text=html.unescape(j.get("content") or ""))  # content is escaped HTML


def fetch_ashby(c):
    board = json.loads(http_get(f"https://api.ashbyhq.com/posting-api/job-board/{url_slug(c['url'])}", retries=2))
    for j in board["jobs"]:
        if j.get("isListed", True):
            yield company_job(c, f"ashby:{j['id']}", j["title"], j["jobUrl"], j.get("location"), j.get("publishedAt"),
                               mode=j.get("workplaceType") or ("remote" if j.get("isRemote") else None),
                               text=j.get("descriptionPlain") or "")


def fetch_smartrecruiters(c):
    slug = url_slug(c["url"])
    data = json.loads(http_get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", {"limit": 100}, retries=2))
    for j in data["content"]:
        loc = j.get("location") or {}
        mode = "remote" if loc.get("remote") else "hybrid" if loc.get("hybrid") else None
        yield company_job(c, f"smartrecruiters:{j['id']}", j["name"], f"https://jobs.smartrecruiters.com/{slug}/{j['id']}",
                           ", ".join(x for x in (loc.get("city"), (loc.get("country") or "").upper()) if x),
                           j.get("releasedDate"), mode=mode)


def fetch_recruitee(c):
    # Works on <slug>.recruitee.com and on custom career domains (career.nextventures.io).
    host = urllib.parse.urlsplit(c["url"]).hostname
    for j in json.loads(http_get(f"https://{host}/api/offers/", retries=2))["offers"]:
        mode = "hybrid" if j.get("hybrid") else "remote" if j.get("remote") else "onsite" if j.get("on_site") else None
        yield company_job(c, f"recruitee:{j['id']}", j["title"], j["careers_url"], j.get("location"),
                           j.get("published_at"), j.get("close_at"), mode=mode,
                           text=f"{j.get('description') or ''} {j.get('requirements') or ''}")


def fetch_bjit(c):
    # bjitgroup.com/career loads its list from this API; its "country" filter returns nothing, so read all.
    data = json.loads(http_get("https://api.bjitgroup.com/job/get-all-by-country",
                               {"itemPerPage": 200, "page": 1}, retries=2))
    for j in data["results"]["jobs"]:
        if str(j.get("active", "True")) != "True" or str(j.get("isDeleted", "False")) == "True":
            continue
        yield company_job(c, f"bjit:{j['_id']}", j["position"], j.get("detailsLink") or c["url"],
                           j.get("country"), j.get("createdAt"))


# Plain careers pages: collect links that look like individual job postings.
_A_TAG = re.compile(r"(?is)<a\b([^>]*)>(.*?)</a>")
_HEADING = re.compile(r"(?is)<h[1-6][^>]*>(.*?)</h[1-6]>")
_JOB_PATH = re.compile(r"/(jobs?|careers?|positions?|openings?|vacanc\w*|circulars?)/"
                       r"(?!(page|category|tag|feed|type|location|department)s?/)[^?#]*[a-z0-9]", re.I)
_GENERIC_TEXT = re.compile(r"^(apply|apply now|apply here|view|view details|view job|details|job details|"
                           r"read more|learn more|see more|more|share|open)\W*$", re.I)


def _title_from_url(url):
    seg = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-1])
    seg = re.sub(r"[-_](?=[0-9a-f-]*\d)[0-9a-f-]{5,}$|[-_]\d+$", "", seg)  # trailing ids
    words = re.sub(r"[-_]+", " ", seg).split()
    acronyms = {"sqa", "qa", "sdet", "ai", "ml", "api", "ui", "ux", "hr", "it", "dba", "ios", "erp", "devops"}
    return " ".join(w.upper() if w.lower() in acronyms else w.capitalize() for w in words)


def _slug_match(url, title):
    """How many words a title shares with the posting's URL."""
    slug = set(re.findall(r"[a-z]{3,}", _title_from_url(url).lower()))
    return len(slug & set(re.findall(r"[a-z]{3,}", title.lower())))


def fetch_html(c):
    page = c["url"]
    if not robots_ok(page):
        raise RuntimeError("robots.txt asks crawlers not to read this page")
    body = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1\s*>", " ", http_get(page, retries=2))
    headings = [(m.start(), clean(m.group(1))) for m in _HEADING.finditer(body)]

    best = {}  # url -> (quality, title)
    for m in _A_TAG.finditer(body):
        href = re.search(r"""href\s*=\s*["']([^"']+)""", m.group(1))
        if not href:
            continue
        url = urllib.parse.urljoin(page, html.unescape(href.group(1))).split("#")[0]
        path = urllib.parse.urlsplit(url).path
        if (url.rstrip("/") == page.rstrip("/") or not _JOB_PATH.search(path)
                or re.search(r"\.(png|jpe?g|gif|webp|svg|css|js|pdf|xml)$", path, re.I)
                or re.search(r"/(log-?in|sign-?in|sign-?up|register|account)/?$", path, re.I)):
            continue
        inner = _HEADING.search(m.group(2))
        first = next((t for t in map(clean, re.split(r"<[^>]+>", m.group(2))) if re.search(r"\w", t)), "")
        text = clean(inner.group(1)) if inner else first
        if text and not _GENERIC_TEXT.match(text) and len(text) <= 150:
            cand = (3, text)
        else:  # "Apply now" button: use the nearest heading above it
            above = [t for pos, t in headings if pos < m.start() and m.start() - pos < 4000 and t]
            cand = (2, above[-1]) if above else (1, _title_from_url(url))
            # The heading above may belong to the previous card: trust the URL when they share no words.
            slug_words = {w for w in re.findall(r"[a-z]{4,}", _title_from_url(url).lower())}
            if cand[0] == 2 and len(slug_words) >= 2 and not slug_words & set(re.findall(r"[a-z]{4,}", cand[1].lower())):
                cand = (1, _title_from_url(url))
        prev = best.get(url, (0, ""))
        if cand[0] > prev[0] or (cand[0] == prev[0] and _slug_match(url, cand[1]) > _slug_match(url, prev[1])):
            best[url] = cand  # several links to one posting: keep the best title (sites sometimes mislink cards)

    # A heading shared by several links is a section title ("Current openings"), not a job title.
    shared = [t for q, t in best.values() if q == 2]
    for url, (q, t) in best.items():
        if q == 2 and shared.count(t) > 1:
            best[url] = (1, _title_from_url(url))
    # Drop "/apply" links when the same page also links the posting itself.
    if any("/apply" not in u for u in best):
        best = {u: v for u, v in best.items() if "/apply" not in u}
    for url, (_, title) in best.items():
        yield company_job(c, url, title, url)


COMPANY_TYPES = {"html": fetch_html, "easyjobs": fetch_easyjobs, "lever": fetch_lever,
                 "greenhouse": fetch_greenhouse, "ashby": fetch_ashby, "recruitee": fetch_recruitee,
                 "smartrecruiters": fetch_smartrecruiters, "bjit": fetch_bjit}


def detect_company_type(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host.endswith(".easy.jobs"):
        return "easyjobs"
    if host == "jobs.lever.co":
        return "lever"
    if host in ("boards.greenhouse.io", "job-boards.greenhouse.io"):
        return "greenhouse"
    if host == "jobs.ashbyhq.com":
        return "ashby"
    if host.endswith(".recruitee.com"):
        return "recruitee"
    if host in ("jobs.smartrecruiters.com", "careers.smartrecruiters.com"):
        return "smartrecruiters"
    if host.endswith("bjitgroup.com"):
        return "bjit"
    return "html"


def fetch_company(c):
    """All postings on one company's page, before the SQA filter."""
    jobs = list(COMPANY_TYPES[c.get("type") or detect_company_type(c["url"])](c))
    if c.get("location"):  # e.g. only the Dhaka roles of a global company
        jobs = [j for j in jobs if not j["location"] or re.search(c["location"], j["location"], re.I)]
    return jobs


def fetch_companies(cfg, con, force=False):
    """Check each enabled company whose last check is older than companies.check_every_hours."""
    co = cfg.get("companies") or {}
    due_before = dt.datetime.now() - dt.timedelta(hours=co.get("check_every_hours", 6))
    last = {r["name"]: r["checked"] for r in con.execute("SELECT name, checked FROM company_status")}
    found = []
    for c in co.get("list", []):
        if not c.get("enabled", True):
            continue
        if not force and last.get(c["name"]) and dt.datetime.fromisoformat(last[c["name"]]) > due_before:
            continue
        jobs, error = [], ""
        try:
            jobs = fetch_company(c)
        except Exception as exc:
            error = str(exc)[:300]
            log.warning("Company %s failed: %s", c["name"], error)
        matched = global_company_jobs(cfg, c, [j for j in jobs if is_match(cfg, j)])
        found.extend(matched)
        con.execute("INSERT OR REPLACE INTO company_status VALUES (?,?,?,?,?)",
                    (c["name"], dt.datetime.now().isoformat(timespec="seconds"), len(jobs), len(matched), error))
        con.commit()
        log.info("company %s: %d postings, %d matching", c["name"], len(jobs), len(matched))
        time.sleep(co.get("delay_seconds", 2))
    return found
