"""LinkedIn's public (guest) job search: Bangladesh jobs, and remote jobs worldwide."""

import datetime as dt
import logging
import random
import re
import time

from jobalert.matching import is_match
from jobalert.net import http_get
from jobalert.text import eligibility, guess_mode, html_field

log = logging.getLogger(__name__)


LINKEDIN_API = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
_LI_CARD = re.compile(r"<li>(.*?)</li>", re.S)


def linkedin_query(keywords):
    """All keywords as one boolean search, which LinkedIn ranks by relevance: one paged search
    instead of one per keyword, so far fewer requests and rate limits."""
    return " OR ".join(f'"{k}"' if " " in k else k for k in keywords)


LI_WORK_TYPE = {"remote": "2", "hybrid": "3"}  # LinkedIn's f_WT filter values
LI_WORLDWIDE = "92000000"  # LinkedIn geoId for "Worldwide"


def fetch_linkedin(cfg):
    """Bangladesh jobs. Two small extra searches (remote, hybrid) label the work arrangement;
    everything else counts as on-site."""
    li = cfg["linkedin"]
    where = {"location": li["location"]}
    modes, seen = {}, set()
    if li.get("label_work_mode", True):
        for mode, wt in LI_WORK_TYPE.items():
            for job in linkedin_search(cfg, {**where, "f_WT": wt}, max_pages=3):
                modes.setdefault(job["id"], (mode, job))
            time.sleep(li.get("delay_seconds", 5))
    searches = [None] + linkedin_extra_searches(li)  # None: the combined search of every keyword
    for i, keywords in enumerate(searches):
        if i:
            time.sleep(li.get("delay_seconds", 5))
        for job in linkedin_search(cfg, where, keywords=keywords):
            if job["id"] in seen:
                continue
            seen.add(job["id"])
            job["work_mode"] = modes[job["id"]][0] if job["id"] in modes else guess_mode(job["title"], job["location"])
            yield job
    for jid, (mode, job) in modes.items():  # labelled results the main search didn't reach
        if jid not in seen:
            yield {**job, "work_mode": mode}


def linkedin_extra_searches(li, now=None):
    """This run's share of linkedin.extra_searches: single-keyword searches ("SQA", "Software Tester")
    that surface jobs the combined search ranks out of reach. extra_per_run of them per run, taking
    turns by half-day, so with checks at 9 AM and 9 PM each one comes round every few days without
    one run asking LinkedIn for too much."""
    extra, n = li.get("extra_searches") or [], li.get("extra_per_run", 4)
    if not extra or n <= 0:
        return []
    if n >= len(extra):
        return list(extra)
    now = now or dt.datetime.now()
    start = ((now.toordinal() * 2 + now.hour // 12) * n) % len(extra)
    return [extra[(start + i) % len(extra)] for i in range(n)]


def fetch_linkedin_global(cfg):
    """Remote jobs anywhere in the world; the card's location is where the employer hires from."""
    for job in linkedin_search(cfg, {"geoId": LI_WORLDWIDE, "f_WT": LI_WORK_TYPE["remote"]},
                                max_pages=cfg.get("global", {}).get("linkedin_pages", 6)):
        label, open_to_bd = eligibility("" if re.search(r"(?i)worldwide", job["location"]) else job["location"])
        yield {**job, "region": "global", "work_mode": "remote", "eligibility": label, "open_to_bd": open_to_bd}


def linkedin_search(cfg, where, max_pages=None, keywords=None):
    li = cfg["linkedin"]
    query = keywords or linkedin_query(li.get("keywords") or cfg["search_keywords"])
    seen, dupes, misses = set(), set(), 0
    for page in range(max_pages or li.get("max_pages", 10)):
        try:
            body = http_get(LINKEDIN_API, {
                "keywords": query, **where,
                "f_TPR": f"r{li['posted_within_seconds']}", "start": page * 10,
            })
        except Exception as exc:  # still rate-limited after backing off: keep what we have
            log.warning("LinkedIn stopped at page %d: %s", page, exc)
            break
        cards = _LI_CARD.findall(body)
        if not cards:
            break
        relevant = 0
        for card in cards:
            m = re.search(r"urn:li:jobPosting:(\d+)", card)
            if not m or m.group(1) in seen:
                continue
            jid = m.group(1)
            seen.add(jid)
            posted = re.search(r'datetime="([^"]+)"', card)
            job = {
                "id": f"linkedin:{jid}",
                "source": "LinkedIn",
                "title": html_field(r'base-search-card__title">(.*?)</h3>', card),
                "company": html_field(r'base-search-card__subtitle">(.*?)</h4>', card),
                "location": html_field(r'job-search-card__location">(.*?)</span>', card),
                "url": f"https://www.linkedin.com/jobs/view/{jid}",
                "posted": posted.group(1) if posted else "",
                "deadline": "", "salary": "", "experience": "",
            }
            key = (job["title"].lower(), job["company"].lower())
            if key in dupes:  # same role posted once per city
                continue
            dupes.add(key)
            relevant += is_match(cfg, job)
            yield job
        # Results are ranked by relevance, so a run of pages without a QA job usually means we're past them
        # (though QA jobs can still follow 3 empty pages, so the default allows 4).
        misses = 0 if relevant else misses + 1
        if misses >= li.get("stop_after_empty_pages", 4):
            break
        # LinkedIn rate-limits the guest API (about one request a minute); a randomized pause draws fewer 429s
        delay = li.get("delay_seconds", 5)
        time.sleep(delay + random.uniform(0, delay / 2))
