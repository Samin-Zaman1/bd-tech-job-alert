"""Finding a company's careers page, so you can add it without hunting for the right link.

Given a company name, it tries the addresses the hosted hiring systems use (jobs.lever.co/<name>,
<name>.easy.jobs…). Given a website, it reads the page for a link to a careers page or a hiring
system. Every find is checked by reading its postings with the same readers a check uses, so a
result is a page that works, with its current number of postings.

    py -m jobalert.sources.discover "Brain Station 23"
    py -m jobalert.sources.discover https://www.example.com.bd
"""

import argparse
import html
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from jobalert.net import http_get
from jobalert.sources.companies import detect_company_type, fetch_company

# Hosted hiring systems with a public feed, and the address each gives a company.
ATS_URLS = {
    "greenhouse": "https://job-boards.greenhouse.io/{}",
    "lever": "https://jobs.lever.co/{}",
    "ashby": "https://jobs.ashbyhq.com/{}",
    "smartrecruiters": "https://jobs.smartrecruiters.com/{}",
    "recruitee": "https://{}.recruitee.com/",
    "easyjobs": "https://{}.easy.jobs/",
}
_LEGAL = {"ltd", "limited", "inc", "llc", "pvt", "private", "plc", "co", "company", "corp", "corporation",
          "bd", "bangladesh", "group"}
_CAREER_PATH = re.compile(r"(?i)/(careers?|jobs?|join[-_]?us|work[-_]?with[-_]?us|vacanc\w*|openings?)(/|$|\.)")
_CAREER_HOST = re.compile(r"(?i)^(careers?|jobs?|hiring|join)\.")
MAX_CHECKS = 10  # pages read to confirm finds from one website


def slugs(name):
    """Likely ids for a company on a hiring system: "Brain Station 23 Ltd" -> brainstation23,
    brain-station-23, brainstation-23, brainstation23ltd, brain-station-23-ltd. Never a single word
    of a longer name: "brain" is someone else's board."""
    words = re.findall(r"[a-z0-9]+", re.sub(r"\(.*?\)", " ", name.lower()))
    core = [w for w in words if w not in _LEGAL] or words
    joined = "".join(core)
    out = [joined, "-".join(core), re.sub(r"(?<=[a-z])(?=\d)", "-", joined), "".join(words), "-".join(words)]
    return [s for s in dict.fromkeys(out) if s]


def _check(name, url, kind):
    """The page as a company entry, with its postings, or None when it doesn't work. SmartRecruiters
    answers an unknown id with an empty list, so there a find needs at least one posting."""
    c = {"name": name, "url": url, "type": kind}
    try:
        jobs = fetch_company(c)
    except Exception:
        return None
    if kind == "smartrecruiters" and not jobs:
        return None
    return {**c, "jobs": len(jobs), "titles": [j["title"] for j in jobs[:5]]}


def _ats_home(url, kind):
    """The board's own address from any link into it (a single posting, an apply page…)."""
    parts = urllib.parse.urlsplit(url)
    if kind in ("recruitee", "easyjobs", "bjit"):
        return f"https://{parts.hostname}/"
    first = parts.path.strip("/").split("/")[0]
    return f"https://{parts.hostname}/{first}" if first else url


def from_name(name):
    """Try every hiring system at every likely id, in parallel."""
    tries = [(ATS_URLS[k].format(s), k) for k in ATS_URLS for s in slugs(name)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        found = pool.map(lambda t: _check(name, *t), tries)
    return [f for f in found if f]


def from_website(url, name=""):
    """A website's careers page or hiring system, checked. Reads the page for links to one, then the
    careers pages it found for links further on (a careers page often just links its hiring system),
    and while no hiring system has turned up, the usual careers addresses too (menus built by
    JavaScript have no links to read)."""
    name = name or company_name(url)
    kind = detect_company_type(url)
    if kind != "html":  # already a hiring-system link
        found = _check(name, _ats_home(url, kind), kind)
        return [found] if found else []
    candidates = _careers_links(url)
    if _careers_page(url):  # the page itself is a careers page
        candidates.setdefault(url.rstrip("/"), "html")
    no_feed = lambda: all(kind == "html" for kind in candidates.values())
    if no_feed():
        for page in list(candidates)[:3]:
            candidates.update(_careers_links(page))
    linked = set(candidates)
    if no_feed():
        for page in _usual_addresses(url):
            candidates.setdefault(page, "html")
    # A careers page on the company's own domain may be a Recruitee board (career.nextventures.io).
    for page, kind in list(candidates.items()):
        if kind == "html" and _CAREER_HOST.match(urllib.parse.urlsplit(page).hostname or ""):
            candidates.setdefault(_ats_home(page, "recruitee"), "recruitee")
    # Hiring systems first: their feeds are more reliable than reading a page.
    ordered = sorted(candidates.items(), key=lambda kv: kv[1] == "html")[:MAX_CHECKS]
    with ThreadPoolExecutor(max_workers=4) as pool:
        found = pool.map(lambda kv: _check(name, *kv), ordered)
    # A hiring system the site links to counts even with no openings today; a plain page, or an
    # address only guessed, needs postings to show it is really the careers page.
    return [f for f in found if f and (f["jobs"] or (f["type"] != "html" and f["url"] in linked))]


def _careers_links(url):
    """{address: type} for links on one page to a hiring system or a careers page on the same site."""
    try:
        body = http_get(url, retries=1, timeout=20)
    except Exception:
        return {}
    found = {}
    for href in re.findall(r"""(?i)href\s*=\s*["']([^"'#]+)""", body):
        link = urllib.parse.urljoin(url, html.unescape(href))
        kind = detect_company_type(link)
        if kind != "html":
            found.setdefault(_ats_home(link, kind), kind)
        elif _same_site(link, url) and _careers_page(link):
            found.setdefault(link.rstrip("/"), "html")
    return found


def _usual_addresses(url):
    """career.example.com, careers.example.com, example.com/careers, example.com/career."""
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    return [f"https://career.{host}", f"https://careers.{host}", f"https://{host}/careers", f"https://{host}/career"]


def _careers_page(url):
    """career.cefalo.com, example.com/careers/, example.com/join-us…"""
    parts = urllib.parse.urlsplit(url)
    return bool(_CAREER_HOST.match(parts.hostname or "") or _CAREER_PATH.search(parts.path))


def _same_site(a, b):
    host = lambda u: (urllib.parse.urlsplit(u).hostname or "").removeprefix("www.")
    ha, hb = host(a), host(b)
    return bool(ha) and (ha == hb or ha.endswith("." + hb) or hb.endswith("." + ha))


def company_name(url):
    """A readable name from a website address: https://www.brainstation-23.com -> Brainstation 23."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    host = re.sub(r"^(www|careers?|jobs)\.", "", host)
    label = host.split(".")[0]
    return " ".join(w.capitalize() for w in re.split(r"[-_]", label) if w)


def find(query):
    """Careers pages for a company name or website, best first: most postings, hiring systems before
    plain pages."""
    query = query.strip()
    if not query:
        raise ValueError("Enter a company name or its website")
    if re.match(r"(?i)^(https?://|www\.)|^[\w-]+(\.[\w-]+)+(/|$)", query):
        url = query if re.match(r"(?i)^https?://", query) else f"https://{query}"
        found = from_website(url)
    else:
        found = from_name(query)
    unique = {f["url"].rstrip("/").lower(): f for f in found}
    return sorted(unique.values(), key=lambda f: (f["type"] == "html", -f["jobs"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", help="company name or website")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    results = find(args.query)
    for f in results:
        print(f"{f['jobs']:>4} postings  {f['type']:<16} {f['url']}")
        for t in f["titles"]:
            print(f"                       · {t}")
    if not results:
        print("Nothing found. Try the company's website, or paste its careers page into the app.")


if __name__ == "__main__":
    main()
