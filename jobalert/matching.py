"""Which jobs you want: title filters per role, experience asked, and fit scoring."""

import logging
import re

from jobalert.text import years_in

log = logging.getLogger(__name__)


def is_match(cfg, job):
    """True if the job is one you're looking for: any of your roles (filters.roles, built from your
    profile) accepts it. A config without roles is a single role: the filters themselves."""
    return explain_match(cfg, job)[0]


is_match = is_match  # the name from when this tool only looked for SQA jobs


def explain_match(cfg, job):
    """(kept, reason): the first role that keeps the job, or why the closest one dropped it (a role
    whose titles matched, rather than one the title has nothing to do with)."""
    f = cfg["filters"]
    reasons = []
    for role in f.get("roles") or [f]:
        kept, reason = _role_match(cfg, f, role, job)
        if kept:
            return True, reason
        reasons.append(reason)
    near = [r for r in reasons if not r.endswith("neither strong_title nor weak_title")]
    return False, (near or reasons or ["no roles in filters"])[0]


def _role_match(cfg, f, r, job):
    """One role's verdict. f holds the shared filters (exclude: non-tech industries, tech_company,
    skip_level); r holds the role's own titles, its own exclude and, for remote boards, the words its
    descriptions must have. When there are no roles, f and r are the same dict."""
    title, company = job["title"], job["company"]
    name = f"{r['name']}: " if r.get("name") else ""
    excludes = [p for p in dict.fromkeys((f.get("exclude"), r.get("exclude"))) if p]
    if any(re.search(p, title, re.I) for p in excludes):
        return False, f"{name}title matches exclude"
    if f.get("skip_level") and re.search(f["skip_level"], title, re.I):  # levels you don't want, e.g. manager
        return False, "title matches skip_level"
    strong = bool(r.get("strong_title")) and re.search(r["strong_title"], title, re.I)
    if not strong:
        if not (r.get("weak_title") and re.search(r["weak_title"], title, re.I)):
            return False, f"{name}title matches neither strong_title nor weak_title"
        if any(re.search(p, company, re.I) for p in excludes):
            return False, f"{name}weak title, and company matches exclude"
    if job.get("region") == "global" and job.get("text") and r.get("software_text"):
        # Remote boards carry every industry ("Pharmacy QA Specialist", "QA Analyst" for medical billing),
        # so there a title needs the role's words in its description, unless the title itself is
        # unmistakable (SDET, QA Engineer, React Developer…).
        if r.get("software_title") and re.search(r["software_title"], title, re.I):
            return True, f"{name}remote job, title matches software_title"
        if strong and r.get("software_company") and re.search(r["software_company"], company, re.I):
            return True, f"{name}remote job at a software company"
        if re.search(r["software_text"], job["text"], re.I):
            return True, f"{name}remote job, description matches software_text"
        return False, f"{name}remote job, description lacks software_text"
    if strong:
        return True, f"{name}title matches strong_title"
    if job.get("tech"):  # posted on a software company's own careers page
        return True, f"{name}weak title on a company careers page"
    if job.get("category") in cfg["bdjobs"]["it_category_ids"]:
        return True, f"{name}weak title in a Bdjobs IT category"
    if re.search(f["tech_company"], company, re.I):
        return True, f"{name}weak title, and company matches tech_company"
    return False, f"{name}weak title, but company doesn't look like tech"


# "5+ years of experience", "3-5 years of hands-on QA experience", "at least 4 years", "minimum 2 yrs"
_YEARS_ASKED = re.compile(r"\b(\d{1,2})\s*\+?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b(?=[^.]{0,40}\bexperience)"
                          r"|\b(?:at least|minimum(?: of)?|min\.?)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)
# Experience levels (some sources give these instead of years) that ask for more than a few years.
_SENIOR_LEVELS = {"senior", "lead", "principal", "staff", "manager", "director", "executive"}


def years_asked(job):
    """The fewest years of experience a posting asks for, or None when it doesn't say. Bdjobs'
    experience field ("At least 3 years", "2 to 5 years") wins; otherwise the lowest figure in the
    title or description, so "3+ years of experience, 5+ preferred" counts as 3."""
    years = years_in(job.get("experience"))
    if years is not None:
        return years
    text = " ".join(str(job.get(k) or "") for k in ("title", "text", "post_text"))
    found = [int(a or b) for a, b in _YEARS_ASKED.findall(text)]
    found = [n for n in found if n <= 12]  # "20 years of experience" is the company talking, not the ask
    return min(found) if found else None


def experience_ok(cfg, job):
    """False when a posting asks for more than filters.max_years of experience: by the years it
    states, or by a level list with no entry or mid level ("Senior", "Senior, Manager").
    Postings that say neither are kept."""
    most = cfg["filters"].get("max_years")
    if most is None:
        return True
    years = years_asked(job)
    if years is not None:
        return years <= most
    levels = {w.strip().lower() for w in re.split(r"[,/]", job.get("experience") or "") if w.strip()}
    return not (levels and levels <= _SENIOR_LEVELS)


def note_years_asked(job):
    """When only the description states the years asked, add them to the experience field
    ("Senior" -> "Senior · 3+ years"). The description isn't stored, so without this the stored job
    would later be judged by its "Senior" tag alone and archived, although it asks for 3 years."""
    if years_in(job.get("experience")) is None:
        years = years_asked(job)
        if years is not None:
            job["experience"] = " · ".join(x for x in (job.get("experience"), f"{years}+ years") if x)
    return job


_JUNIOR = re.compile(r"\b(intern|internship|junior|jr|entry[ _-]?level|entry|fresher|freshers|graduate|trainee|beginner"
                     r"|apprentice|associate|i|any|no experience)\b", re.I)
_MID = re.compile(r"\b(mid|mid-level|middle|intermediate|ii|pleno)\b", re.I)
_SENIOR = re.compile(r"\b(senior|sr|lead|principal|staff|iii|s[eê]nior)\b", re.I)


def experience_band(job):
    """("junior" | "mid" | "experienced" | "", years) for the board's experience filter and sort, from the
    years stated (0–1 junior, 2–3 mid, 4+ experienced) or else the level or title ("Junior QA", "Mid-level",
    "Senior"). years is the figure stated, or None."""
    years = years_in(job.get("experience"))
    if years is not None:
        return ("junior" if years <= 1 else "mid" if years <= 3 else "experienced"), years
    if _SENIOR.search(job.get("title") or ""):  # "TEST LEAD" tagged "Entry-level" by its source
        return "experienced", None
    words = f"{job.get('experience') or ''} {job.get('title') or ''}"
    for band, pattern in (("junior", _JUNIOR), ("mid", _MID), ("experienced", _SENIOR)):
        if pattern.search(words):
            return band, None
    return "", None


def global_title_skipped(cfg, job):
    """True for a Global-board job whose title is above the level you want (global.skip_title, e.g.
    Senior / Lead / Staff): abroad those ask for 5+ years. The Bangladesh board keeps them, since
    "Senior SQA" there often means 3 years. A posting that states years within filters.max_years is
    kept whatever its title ("Senior QA Engineer, at least 4 years")."""
    pattern = (cfg.get("global") or {}).get("skip_title")
    if not (pattern and job.get("region") == "global" and re.search(pattern, job["title"], re.I)):
        return False
    years, most = years_asked(job), cfg["filters"].get("max_years")
    return not (years is not None and most is not None and years <= most)


def fit_score(cfg, job):
    """How well a job matches your profile: the summed weights of the config fit.terms found in its
    title, experience and (where the source gives one) description. Returns (score, "label +3, …")."""
    text = " ".join(str(job.get(k) or "") for k in ("title", "experience", "text", "post_text"))
    score, hits = 0, []
    for t in (cfg.get("fit") or {}).get("terms", []):
        if re.search(t["pattern"], text, re.I):
            score += t["weight"]
            hits.append(f"{t['label']} {t['weight']:+d}")
    return score, ", ".join(hits)
