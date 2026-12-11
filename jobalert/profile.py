"""Builds your search from your profile: the roles you want, your level, your skills (from your CV
or picked by hand) and, optionally, industries. It writes the parts of config.json the job search
reads (keywords for each site, title filters, fit scoring), so the search is tuned to you the way
it would be if you'd written all of it by hand.

A profile (config.json -> "profile"):
    roles        role ids from catalog/roles.json, e.g. ["sqa"] or ["frontend", "fullstack"]
    level        "fresher" | "junior" | "mid" | "senior" (catalog/common.json -> levels)
    max_years    optional: drop jobs asking for more years than this (default: from level)
    skills       skill ids from catalog/skills.json (what your CV shows, or what you picked)
    industries   optional industry ids from catalog/industries.json
    cities       optional: where in Bangladesh you'd work, e.g. ["Dhaka", "Chattogram"]
    extra_keywords / blocked_keywords   your own additions and removals
    remote       also search remote jobs open to Bangladesh (the Global board)

    py -m jobalert.profile --roles sqa frontend --level junior --skills playwright typescript
                                       # prints the search it would build, without saving
"""

import argparse
import copy
import json
import re
import sys
from functools import lru_cache

from jobalert import paths
from jobalert.config import load_config

CATALOG = paths.CATALOG_DIR
LEVELS = ("fresher", "junior", "mid", "senior")
DEV_ROLES = {"frontend", "backend", "fullstack", "software_engineer", "mobile", "game_dev"}
# Skills employers put in job titles ("React Developer", "Laravel Developer"), with the word they use.
TITLE_SKILLS = {
    "javascript": "JavaScript", "typescript": "TypeScript", "python": "Python", "java": "Java", "csharp": "C#",
    "cpp": "C++", "php": "PHP", "golang": "Golang", "ruby": "Ruby", "rust": "Rust", "kotlin": "Kotlin",
    "swift": "Swift", "react": "React", "nextjs": "Next.js", "vue": "Vue.js", "angular": "Angular",
    "wordpress": "WordPress", "shopify": "Shopify", "nodejs": "Node.js", "nestjs": "NestJS", "laravel": "Laravel",
    "django": "Django", "spring": "Spring Boot", "dotnet": ".NET", "rails": "Ruby on Rails", "flutter": "Flutter",
    "android": "Android", "ios": "iOS", "react_native": "React Native", "unity": "Unity", "unreal": "Unreal",
}

# Caps keep each site's share of a check small: Bdjobs and skill.jobs search once per keyword,
# and LinkedIn's combined search is one URL.
CAPS = {"search_keywords": 30, "linkedin_combined": 25, "linkedin_extra": 15, "linkedin_jobs": 30,
        "short": 10, "posts": 15, "remote": 30, "remote_broad": 8, "jobicy": 12}


@lru_cache(maxsize=None)
def catalog():
    """{"roles": {id: role}, "skills": {id: skill}, "industries": {id: industry}, "companies": [...],
    "common": {...}}"""
    load = lambda name: json.loads((CATALOG / name).read_text(encoding="utf-8"))
    return {"roles": {r["id"]: r for r in load("roles.json")["roles"]},
            "skills": {s["id"]: s for s in load("skills.json")["skills"]},
            "industries": {i["id"]: i for i in load("industries.json")["industries"]},
            "companies": load("companies.json")["companies"],
            "common": load("common.json")}


def default_profile():
    return {"roles": [], "level": "junior", "max_years": None, "skills": [], "industries": [],
            "cities": [], "extra_keywords": [], "blocked_keywords": [], "remote": True}


def _interleave(lists, cap):
    """Take items from each list in turn (so every role gets a share), case-insensitively unique."""
    out, seen = [], set()
    for i in range(max((len(l) for l in lists), default=0)):
        for l in lists:
            if i < len(l) and l[i].lower() not in seen:
                seen.add(l[i].lower())
                out.append(l[i])
    return out[:cap]


def _finish(items, profile, cap):
    """Your extra keywords first, blocked ones removed, then capped."""
    blocked = {k.lower() for k in profile.get("blocked_keywords") or []}
    extra = [k for k in profile.get("extra_keywords") or [] if k.strip()]
    return [k for k in _interleave([extra, items], cap + len(extra)) if k.lower() not in blocked][:cap]


def _without_manager(pattern):
    """Drop "manager" from a skip pattern, for roles whose titles say manager (Product Manager)."""
    return re.sub(r"\|manager(?=[|)])|(?<=\()manager\|", "", pattern)


def _years_pattern(numbers):
    alt = "|".join(str(n) for n in sorted(numbers, reverse=True))  # longest first: 12 before 1
    return rf"(?<![-–\d] )(?<![-–\d])(?<!to )\b(?:{alt})\s*\+?\s*(?:years|yrs)"


def fit_terms(profile, roles, max_years):
    """Fit scoring (config fit.terms) in the style of a hand-written list: what your CV shows ranks
    jobs up, a stack you don't have ranks them down, and so do posts asking for more years."""
    cat = catalog()
    core = list(dict.fromkeys(s for r in roles for s in r["core_skills"]))
    mine = [s for s in profile.get("skills") or [] if s in cat["skills"]]
    terms = []
    term = lambda sid, w, label=None: terms.append(
        {"label": label or cat["skills"][sid]["name"], "pattern": cat["skills"][sid]["pattern"], "weight": w})
    for sid in mine:
        term(sid, 3 if sid in core else 2)
    if mine:  # a CV or picked skills: languages your roles use that you don't have rank lower
        for sid in core:
            if sid not in mine and cat["skills"][sid]["category"] == "language":
                term(sid, -1, f"{cat['skills'][sid]['name']} (not in your skills)")
    else:  # nothing known about you yet: the roles' own skills rank jobs up a little
        for sid in core:
            term(sid, 1)
    for iid in profile.get("industries") or []:
        if iid in cat["industries"]:
            ind = cat["industries"][iid]
            terms.append({"label": ind["name"], "pattern": ind["terms"], "weight": 1})
    level = profile.get("level") or "junior"
    if level in ("fresher", "junior"):
        terms.append({"label": "Junior/mid level", "weight": 1, "pattern":
                      r"\b(?:junior|jr\.?|entry[- ]level|associate|trainee|fresher|mid[- ]level|intermediate)\b"})
    elif level == "senior":
        terms.append({"label": "Senior level", "weight": 1, "pattern": r"\b(?:senior|sr\.?|lead|principal|staff)\b"})
    terms.append({"label": "Other language required", "weight": -3, "pattern":
                  r"(?:fluent|native|proficien\w*)[^.]{0,40}\b(german|french|spanish|dutch|japanese|portuguese|italian|polish|arabic)\b|\(m/[fw]/d\)"})
    if max_years < 20:
        terms.append({"label": f"{max_years} years asked", "weight": -1, "pattern": _years_pattern([max_years])})
        terms.append({"label": f"{max_years + 1}+ years asked", "weight": -2,
                      "pattern": _years_pattern(range(max_years + 1, 21))})
    return terms


def build_config(profile, base):
    """A copy of config `base` with every search setting rebuilt from `profile`. Your notification
    settings, sessions, schedules and company list are kept."""
    cat = catalog()
    profile = {**default_profile(), **(profile or {})}
    roles = [cat["roles"][r] for r in profile["roles"] if r in cat["roles"]]
    if not roles:
        raise ValueError("Choose at least one role")
    level = profile["level"] if profile["level"] in LEVELS else "junior"
    preset = cat["common"]["levels"][level]
    max_years = int(profile.get("max_years") or preset["max_years"])
    managers = any(r.get("manager_titles") for r in roles)
    skip_level = _without_manager(preset["skip_level"]) if managers else preset["skip_level"]
    global_skip = _without_manager(preset["global_skip"]) if managers else preset["global_skip"]

    # Job titles from your skills: a React developer also gets "React Developer" searches.
    named = []
    if any(r["id"] in DEV_ROLES for r in roles):
        core = {s for r in roles for s in r["core_skills"]}
        named = [f"{TITLE_SKILLS[s]} Developer" for s in profile["skills"] if s in TITLE_SKILLS and s in core][:6]
    keywords = _interleave([r["keywords"] for r in roles] + [named], 999)
    short = _interleave([r["short_keywords"] for r in roles], 999)
    posts = _interleave([r["post_keywords"] for r in roles], 999)
    places = [c for c in profile.get("cities") or [] if c] or ["Bangladesh", "Dhaka"]
    post_queries = _interleave([[f"hiring {kw} {place}" for kw in posts] for place in places], 999)
    remote = _interleave([r["remote_queries"] for r in roles], 999)
    broad = _interleave([r["remote_broad_queries"] for r in roles], 999)

    cfg = copy.deepcopy(base)
    cfg["profile"] = profile
    cfg["search_keywords"] = _finish(keywords, profile, CAPS["search_keywords"])
    cfg["filters"] = {
        "_help": "Built from your profile (jobalert/profile.py); edit the profile and rebuild rather than editing these. "
                 "roles: one filter set per role, a job is kept if any role keeps it (see catalog/roles.json). "
                 "exclude: non-tech industries. tech_company: company-name words that make a vague title count. "
                 "skip_level: seniority you don't want. max_years: drop jobs asking for more years than this.",
        "roles": [{k: r[k] for k in ("name", "strong_title", "weak_title", "exclude", "software_text",
                                     "software_title", "software_company") if r.get(k)} for r in roles],
        "exclude": cat["common"]["exclude"],
        "tech_company": cat["common"]["tech_company"],
        "skip_level": skip_level,
        "max_years": max_years,
    }
    cfg.setdefault("fit", {})["terms"] = fit_terms(profile, roles, max_years)

    li = cfg.setdefault("linkedin", {})
    li["keywords"] = _finish(keywords, profile, CAPS["linkedin_combined"])
    li["extra_searches"] = _finish(keywords, profile, CAPS["linkedin_extra"])
    cfg.setdefault("linkedin_jobs", {})["keywords"] = _finish(keywords, profile, CAPS["linkedin_jobs"])
    cfg.setdefault("linkedin_posts", {})["queries"] = post_queries[:CAPS["posts"]]
    cfg.setdefault("skilljobs", {})["searches"] = _finish([s.lower() for s in short], profile, CAPS["short"])
    cfg.setdefault("nextjobz", {})["searches"] = _finish([s.lower() for s in short], profile, CAPS["short"])

    g = cfg.setdefault("global", {})
    g["skip_title"] = global_skip
    g.setdefault("himalayas", {})["queries"] = remote[:CAPS["remote"]]
    g["himalayas"]["worldwide_queries"] = broad[:CAPS["remote_broad"]]
    g.setdefault("workable", {})["queries"] = _interleave([short, broad], CAPS["remote_broad"] + 4)
    g["workable"]["worldwide_queries"] = broad[:CAPS["remote_broad"]]
    g.setdefault("jobicy", {})["tags"] = remote[:CAPS["jobicy"]]
    cfg.setdefault("sources", {})["global"] = bool(profile.get("remote", True))
    co = cfg.setdefault("companies", {})
    co["list"] = company_list(co.get("list") or [], co.get("removed") or [], remote=bool(profile.get("remote", True)))
    return cfg


def company_list(current, removed=(), remote=True):
    """Your company list with the shared directory (catalog/companies.json) merged in. Companies you
    added yourself are kept as they are. Directory companies are refreshed from the directory (marked
    "directory": true), keeping whether you paused them; ones you removed (companies.removed) stay out,
    and international ones (board "global") come only with remote jobs on. A directory company already
    in your list under its name or page is yours, and isn't added twice."""
    key = lambda name: re.sub(r"[^a-z0-9]+", "", name.lower())
    page = lambda url: url.lower().split("://")[-1].removeprefix("www.").rstrip("/")
    own = [c for c in current if not c.get("directory")]
    paused = {key(c["name"]) for c in current if c.get("directory") and c.get("enabled") is False}
    skip = {key(n) for n in removed} | {key(c["name"]) for c in own}
    own_pages = {page(c["url"]) for c in own}
    added = [{**c, "enabled": key(c["name"]) not in paused, "directory": True}
             for c in catalog()["companies"]
             if key(c["name"]) not in skip and page(c["url"]) not in own_pages and (remote or c.get("board") != "global")]
    return own + added


def summary(cfg):
    """What the built search looks like, in a few lines."""
    p, f = cfg["profile"], cfg["filters"]
    lines = [f"Roles: {', '.join(r['name'] for r in f['roles'])}  ·  level {p['level']}, up to {f['max_years']} years asked",
             f"Job-board keywords ({len(cfg['search_keywords'])}): {', '.join(cfg['search_keywords'])}",
             f"LinkedIn hiring-post searches: {', '.join(cfg['linkedin_posts']['queries'][:6])}…",
             "Fit: " + ", ".join(f"{t['label']} {t['weight']:+d}" for t in cfg["fit"]["terms"])]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--roles", nargs="+", default=[], help="role ids: " + ", ".join(catalog()["roles"]))
    ap.add_argument("--level", choices=LEVELS, default="junior")
    ap.add_argument("--skills", nargs="*", default=[])
    ap.add_argument("--industries", nargs="*", default=[])
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cfg = build_config({"roles": args.roles, "level": args.level, "skills": args.skills,
                        "industries": args.industries}, load_config())
    print(summary(cfg))


if __name__ == "__main__":
    main()
