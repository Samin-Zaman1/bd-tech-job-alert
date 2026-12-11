"""Bangladesh job boards: Bdjobs, skill.jobs and NextJobz."""

import json
import logging
import re
import time

from jobalert.dedupe import company_key
from jobalert.net import http_get
from jobalert.salary import salary_text
from jobalert.text import clean, date_iso, guess_mode, next_payload, next_value

log = logging.getLogger(__name__)


BDJOBS_API = "https://api.bdjobs.com/Jobs/api/JobSearch/GetJobSearch"


def fetch_bdjobs(cfg):
    seen = set()
    for keyword in cfg["search_keywords"]:
        page = 1
        while True:
            try:
                data = json.loads(http_get(BDJOBS_API, {
                    "keyword": keyword, "pg": page, "rpp": 100,
                    "isPro": 0, "ToggleJobs": "true",
                }, headers={"Origin": "https://bdjobs.com", "Referer": "https://bdjobs.com/h/jobs"}))
            except Exception as exc:  # keep the other keywords' results
                log.warning("Bdjobs keyword %r page %d skipped: %s", keyword, page, exc)
                break
            rows = (data.get("data") or []) + (data.get("premiumData") or [])
            for r in rows:
                jid = str(r.get("Jobid"))
                if jid in seen:
                    continue
                seen.add(jid)
                place = (r.get("WorkPlace") or "").lower()  # "Office", "Home" or both
                mode = ("hybrid" if "home" in place and "office" in place else "remote" if "home" in place
                        else guess_mode(r.get("jobTitle")))
                yield {
                    "work_mode": mode,
                    "id": f"bdjobs:{jid}",
                    "source": "Bdjobs",
                    "title": (r.get("jobTitle") or "").strip(),
                    "company": (r.get("companyName") or "").strip(),
                    "location": r.get("location") or "",
                    "url": f"https://bdjobs.com/h/details/{jid}",
                    "posted": r.get("publishDate") or "",
                    "deadline": r.get("deadline") or "",
                    "salary": r.get("Salary") or "",
                    "experience": r.get("experience") or "",
                    "category": r.get("Cat_id"),
                }
            total_pages = int((data.get("common") or {}).get("totalpages") or 1)
            if page >= total_pages or not rows:
                break
            page += 1


SKILLJOBS = "https://skill.jobs"


def fetch_skilljobs(cfg):
    """skill.jobs, read from its search page, which carries the matching jobs as data for its scripts
    (its job API is off limits in robots.txt). A small board, so each search returns all its matches."""
    seen = set()
    for q in (cfg.get("skilljobs") or {}).get("searches") or ["qa", "sqa", "test", "quality", "automation"]:
        try:
            payload = next_payload(http_get(f"{SKILLJOBS}/browse-jobs", {"search": q}, retries=2))
        except Exception as exc:
            log.warning("skill.jobs %r skipped: %s", q, exc)
            continue
        for j in next_value(payload, "initialJobs") or []:
            if j["slug"] in seen or j.get("isExpired"):
                continue
            seen.add(j["slug"])
            company = j.get("company_name") or (j.get("company_info") or {}).get("name") or ""
            title = j.get("title") or ""
            m = re.fullmatch(r"(.*?)\s*\(([^()]*)\)\s*", title)  # "QA Engineer Intern (Kaizenext)"
            if m and m[1] and company_key(m[2]) == company_key(company):
                title = m[1]
            place = (j.get("workplace") or "").lower()  # "Work From Office", "Work From Home", "Hybrid System"
            hi = j.get("max_salary") or 0
            yield {
                "id": f"skilljobs:{j['slug']}", "source": "skill.jobs", "title": clean(title), "company": clean(company),
                "location": j.get("location") or j.get("division") or "", "url": f"{SKILLJOBS}/jobs/{j['slug']}",
                "posted": date_iso(j.get("created_at"), "%b %d, %Y"), "deadline": date_iso(j.get("end_date"), "%b %d, %Y"),
                "salary": salary_text(j.get("min_salary"), hi, "Tk.") if hi else "Negotiable" if j.get("isNegotiable") else "",
                "experience": j.get("level") or "",
                "work_mode": "hybrid" if "hybrid" in place else "remote" if "home" in place else "onsite",
            }
        time.sleep(1)


NEXTJOBZ = "https://nextjobz.com.bd"
_NJ_CARD = re.compile(r'<a [^>]*href="(/jobs/[^"?#]+-(IJOB\d+))"')
# The slot after experience: a job type, or sometimes the work arrangement ("On-Site").
NJ_TYPE = re.compile(r"(?i)^(full[- ]time|part[- ]time|contract\w*|intern\w*|freelance|temporary|"
                      r"on[- ]?site|remote|hybrid|work from (?:home|office))$")


def nextjobz_cards(body):
    """(path, id, [text pieces]) per job card on a NextJobz results page. A card reads: title, company,
    experience, job type, location, salary, skill tags…, "Deadline", date."""
    body = re.sub(r"(?is)<(svg|style|script)\b.*?</\1\s*>", " ", body)
    marks = list(_NJ_CARD.finditer(body))
    for m, nxt in zip(marks, marks[1:] + [None]):
        seg = body[m.start():nxt.start() if nxt else m.start() + 6000]
        parts = [p for p in (clean(t) for t in re.split(r"<[^>]+>", seg)) if p]
        if "Deadline" in parts:
            parts = parts[:parts.index("Deadline") + 2]
        yield m[1], m[2], parts


def fetch_nextjobz(cfg):
    """NextJobz, read from its public job search pages (10 jobs a page)."""
    nj = cfg.get("nextjobz") or {}
    seen = set()
    for q in nj.get("searches") or ["sqa", "qa", "software tester", "test engineer", "quality assurance"]:
        for page in range(1, nj.get("pages", 3) + 1):
            try:
                body = http_get(f"{NEXTJOBZ}/jobs", {"q": q, "page": page}, retries=2)
            except Exception as exc:
                log.warning("NextJobz %r page %d skipped: %s", q, page, exc)
                break
            cards = list(nextjobz_cards(body))
            for path, jid, parts in cards:
                if jid in seen or len(parts) < 2:
                    continue
                seen.add(jid)
                kind = next((i for i, p in enumerate(parts) if NJ_TYPE.match(p)), None)
                after = lambda n: parts[kind + n] if kind is not None and kind + n < len(parts) and parts[kind + n] != "Deadline" else ""
                skills = parts[kind + 3:-2] if kind is not None and "Deadline" in parts else []
                location = after(1)
                yield {
                    "id": f"nextjobz:{jid}", "source": "NextJobz", "title": parts[0], "company": parts[1],
                    "location": location, "url": NEXTJOBZ + path, "posted": "",
                    "deadline": date_iso(parts[-1], "%d %b, %Y") if "Deadline" in parts else "",
                    "salary": after(2), "experience": parts[2] if kind == 3 else "",
                    "text": ", ".join(skills),  # skill tags: used for fit, and to tell software QA from factory QA
                    "tech": any(re.search(r"(?i)software|selenium|playwright|cypress|automation test|api test", s) for s in skills),
                    "work_mode": guess_mode(parts[0], location, parts[kind] if kind is not None else ""),
                }
            total = re.search(r"(\d+)\s+Jobs? Found", body)
            if not cards or page * 10 >= int(total[1] if total else 0):
                break
            time.sleep(2)
