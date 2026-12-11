"""Telling when two postings are the same job: normalized company + title keys, reposters,
and apply emails that tie a LinkedIn post to a listing."""

import logging
import re

from jobalert.salary import salary_range
from jobalert.text import years_in

log = logging.getLogger(__name__)


_CO_SUFFIX = re.compile(r"\b(ltd|limited|inc|llc|pvt|private|plc|co|company|corp|corporation|gmbh|ab|s\.?a|"
                        r"bd|bangladesh|group)\b\.?")
_TITLE_TAGS = re.compile(r"\((?:[^)]*\b(?:remote|hybrid|on-?site|contract|location)s?\b[^)]*|m/[fwd]/[fwd]|f/m/d)\)|\[[^\]]*\]")
_TITLE_WORDS = re.compile(r"\b(remote|hybrid|on-?site|full[- ]time|part[- ]time|contract|urgent(?:ly)?|hiring)\b")


def company_key(company):
    co = re.sub(r"\(.*?\)|\[.*?\]|\s\|.*$", " ", (company or "").lower())  # "Binance (Lever)", "CoverGo | Insurtech"
    return re.sub(r"[^a-z0-9]+", "", _CO_SUFFIX.sub(" ", co))


def title_key(title):
    t = (title or "").lower().replace("sr.", "senior ").replace("jr.", "junior ")
    t = _TITLE_WORDS.sub(" ", re.sub(r"\s\|.*$", " ", _TITLE_TAGS.sub(" ", t)))
    return re.sub(r"[^a-z0-9]+", "", t)


def dup_key(title, company):
    """Company + title, normalized, so one job found on two sources (or reposted) is tracked once:
    "Canonical Ltd" / "QA Engineer (Remote) | Contract" == "canonical" / "QA Engineer".
    Different titles at one company ("QA Engineer" vs "Senior QA Engineer") stay separate.
    Empty when there's no title to go on."""
    t = title_key(title)
    return f"{company_key(company)}|{t}" if t else ""


def _is_reposter(reposters):
    keys = {company_key(r) for r in reposters}
    return lambda company: company_key(company) in keys


_EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
_FREE_MAIL = {"gmail", "googlemail", "yahoo", "ymail", "hotmail", "outlook", "live", "msn", "icloud", "aol",
              "proton", "protonmail", "gmx", "mail", "zoho", "yandex"}
_TLDS = {"com", "net", "org", "io", "co", "bd", "ai", "app", "tech", "info", "biz", "dev", "us", "uk", "in", "edu", "gov"}
_LEVEL = re.compile(r"\b(senior|sr|junior|jr|mid|lead|principal|staff|head|manager|intern|internship|trainee)\b")
_LEVEL_ALIAS = {"sr": "senior", "jr": "junior", "internship": "intern"}


def _email(job):
    """The apply email (LinkedIn posts keep it in experience as "Apply: …"), lowercased, or ""."""
    m = _EMAIL.search(job.get("experience") or "")
    return m.group(0).lower() if m else ""


def _email_company(email):
    """pridesys from career@pridesys.com / hr@mail.pridesys.com.bd; "" for free mail like gmail."""
    parts = [p for p in email.split("@")[-1].split(".") if p not in _TLDS]
    name = re.sub(r"[^a-z0-9]+", "", parts[-1]) if parts else ""
    return "" if name in _FREE_MAIL or len(name) < 4 else name


def _levels(title):
    return {_LEVEL_ALIAS.get(w, w) for w in _LEVEL.findall((title or "").lower())}


def _same_job_by_email(a, b):
    """Two jobs tied together by an apply email: the same address, or one's email domain naming the
    other's company (career@pridesys.com ↔ "Pridesys IT Limited"). The title wording may differ, but
    the seniority words must agree ("Senior" vs none stays apart), and experience/salary, when both
    give one, must not clearly differ."""
    if a["region"] != b["region"] or a["levels"] != b["levels"]:
        return False
    if not (a["email"] and a["email"] == b["email"]
            or any(x["domain"] and y["co"] and (y["co"].startswith(x["domain"]) or x["domain"].startswith(y["co"]))
                   for x, y in ((a, b), (b, a)))):
        return False
    if a["years"] is not None and b["years"] is not None and abs(a["years"] - b["years"]) >= 2:
        return False
    sa, sb = a["salary"], b["salary"]
    return not (sa and sb and (sa[1] < sb[0] or sb[1] < sa[0]))


def keep_first(reposters=()):
    """Sort key for feeding dedup_index: listings first, then emailed posts, then reposters' copies,
    so the copy that gets dropped is the least informative one."""
    is_rep = _is_reposter(reposters)
    return lambda j: (is_rep(j["company"]), bool(_email(j)))


def dedup_index(reposters=()):
    """match(job) -> id of the tracked job it duplicates, or None after remembering it as tracked.
    A duplicate has the same dup_key; or is a reposter's copy (a recruiter account that re-posts
    other companies' jobs under its own name) of a job with the same title on the same board; or
    is tied to a tracked job by its apply email (see _same_job_by_email).
    Feed it jobs in keep_first order so copies find their originals."""
    is_rep = _is_reposter(reposters)
    exact, titles = {}, {}  # dup_key -> id; (region, title key) -> id of a non-reposter job
    known = []  # facts of every tracked job, for the email rule
    def match(j):
        key = dup_key(j["title"], j["company"]) or j["id"]
        t = (j.get("region") or "bd", title_key(j["title"]))
        rep = is_rep(j["company"])
        if key in exact:
            return exact[key]
        if rep and t[1] and t in titles:
            return titles[t]
        email = _email(j)
        facts = {"id": j["id"], "region": t[0], "levels": _levels(j["title"]), "email": email,
                 "domain": _email_company(email), "co": "" if rep else company_key(j["company"]),
                 "years": years_in(j.get("experience")), "salary": salary_range(j.get("salary"))}
        same = next((f["id"] for f in known if (email or f["email"]) and _same_job_by_email(facts, f)), None)
        if same:
            return same
        exact[key] = j["id"]
        if not rep and t[1]:
            titles.setdefault(t, j["id"])
        known.append(facts)
        return None
    return match
