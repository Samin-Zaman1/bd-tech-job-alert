"""Reading, checking and saving config.json (your settings). A missing config.json starts as a copy of
config.example.json."""

import json
import os
import re
import shutil

from jobalert import paths


class ConfigError(ValueError):
    """A setting that can't be saved; the message says which and why."""


def load_config():
    if not paths.CONFIG_PATH.exists():
        shutil.copyfile(paths.EXAMPLE_CONFIG_PATH, paths.CONFIG_PATH)
    return json.loads(paths.CONFIG_PATH.read_text(encoding="utf-8"))


def _check_regex(where, pattern):
    try:
        re.compile(pattern or "")
    except re.error as exc:
        raise ConfigError(f"{where} is not a valid regex: {exc}")


def validate_company(c):
    from jobalert.sources.companies import COMPANY_TYPES
    if not str(c.get("name") or "").strip():
        raise ConfigError("Every company needs a name")
    if not re.match(r"https?://[^/\s]+\.[^/\s]+", c.get("url") or ""):
        raise ConfigError(f"{c['name']}: enter a full careers page URL (https://…)")
    if c.get("type") not in COMPANY_TYPES:
        raise ConfigError(f"{c['name']}: unknown type {c.get('type')!r}")
    _check_regex(f"{c['name']}: location filter", c.get("location"))


def validate_config(cfg):
    """Raise ConfigError for anything the search couldn't use."""
    f = cfg.get("filters") or {}
    # Built from a profile: one filter set per role. Hand-made: the title filters sit in filters itself.
    checks = [("filters", f, ("tech_company", "exclude", "skip_level"))]
    checks += [(f"filters.roles[{r.get('name', i)}]", r, ("strong_title", "weak_title", "exclude", "software_text",
                                                          "software_title", "software_company"))
               for i, r in enumerate(f.get("roles") or [])] or [("filters", f, ("strong_title", "weak_title"))]
    for where, d, keys in checks:
        for key in keys:
            _check_regex(f"{where}.{key}", d.get(key))
    for t in (cfg.get("fit") or {}).get("terms") or []:
        _check_regex(f"fit term {t.get('label')!r}", t.get("pattern"))
    if not cfg.get("search_keywords"):
        raise ConfigError("Add at least one search keyword")
    names = set()
    for c in (cfg.get("companies") or {}).get("list", []):
        validate_company(c)
        if c["name"].lower() in names:
            raise ConfigError(f"Two companies are named {c['name']!r}")
        names.add(c["name"].lower())


def save_config(cfg):
    """Validate and write config.json. Written to a temporary file first, so a crash mid-write can't
    leave a half-written config."""
    validate_config(cfg)
    tmp = paths.CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, paths.CONFIG_PATH)
