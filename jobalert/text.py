"""Small parsing helpers shared by the sources: cleaning HTML, dates, work mode, who may apply."""

import datetime as dt
import hashlib
import html
import json
import logging
import re
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)


_REMOTE = re.compile(r"\b(remote|work from home|wfh|home[- ]based|fully distributed)\b", re.I)
_HYBRID = re.compile(r"\bhybrid\b", re.I)


def guess_mode(*texts, default="onsite"):
    """Work arrangement from free text; most Bangladesh jobs that don't say otherwise are on-site."""
    text = " ".join(t or "" for t in texts)
    if _HYBRID.search(text):
        return "hybrid"
    if _REMOTE.search(text):
        return "remote"
    return default


# Restrictions a Bangladesh resident fits: worldwide, Asia / APAC / South Asia, Bangladesh itself, or a
# time zone window that includes Dhaka's (UTC+6).
_OPEN_TO_BD = re.compile(r"(?i)\b(worldwide|world ?wide|anywhere|global(?:ly)?|international|any (?:country|location)"
                         r"|bangladesh|asia|apac|asia[- ]pacific|south ?asia)\b|\b(?:utc|gmt) ?\+ ?0?6\b")


NOT_STATED = "Not stated"  # a source that says nothing about who may apply: kept, and counted as open


def eligibility(restriction):
    """(label, open_to_bd) for a remote job's location restriction, e.g. "Worldwide" or "United States".
    NOT_STATED stays as the label and counts as open, since nothing rules Bangladesh out."""
    text = re.sub(r"\s+", " ", restriction or "").strip(" ,;")
    if not text or re.fullmatch(r"(?i)(100% )?(remote|worldwide|anywhere( in the world)?|global|remote,? worldwide)", text):
        return "Worldwide", 1
    if text == NOT_STATED:
        return NOT_STATED, 1
    open_to_bd = int(bool(_OPEN_TO_BD.search(text)))
    parts = [p.strip() for p in re.split(r"[,;]", text) if p.strip()]
    if len(text) > 80 and len(parts) > 3:  # a long country list: "Albania, Andorra, Austria +40 more"
        return countries_label(parts), open_to_bd
    return text[:80], open_to_bd


def countries_label(countries):
    """"Spain, France, Poland +3 more" for a remote job listed once per country it hires in."""
    names = list(dict.fromkeys(c for c in countries if c))
    return ", ".join(names[:3]) + (f" +{len(names) - 3} more" if len(names) > 3 else "")


def html_field(pattern, text):
    m = re.search(pattern, text, re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""


def date_iso(text, fmt):
    """"Nov 26, 2026" (with fmt "%b %d, %Y") → "2026-11-26"; the text unchanged if it doesn't parse."""
    try:
        return dt.datetime.strptime((text or "").strip(), fmt).date().isoformat()
    except ValueError:
        return text or ""


def next_payload(body):
    """The data a Next.js page hands its scripts (the self.__next_f.push chunks), decoded into one string."""
    return "".join(json.loads(f'"{s}"') for s in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', body))


def next_value(payload, key):
    """The JSON value of the first "key": in a Next.js payload, or None."""
    m = re.search(rf'"{re.escape(key)}":\s*', payload)
    return json.JSONDecoder().raw_decode(payload, m.end())[0] if m else None


def epoch_iso(seconds):
    return dt.datetime.fromtimestamp(seconds, dt.timezone.utc).isoformat(timespec="seconds") if seconds else ""


def short_hash(text):
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def url_slug(url, host_suffix=None):
    """First path segment (jobs.lever.co/<slug>) or subdomain (<slug>.easy.jobs)."""
    parts = urllib.parse.urlsplit(url)
    if host_suffix:
        return parts.hostname.removesuffix(host_suffix)
    return parts.path.strip("/").split("/")[0]


def ms_to_iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec="seconds") if ms else ""


def years_in(experience):
    m = re.search(r"(\d+)(?:\s*(?:-|–|to)\s*\d+)?\s*\+?\s*(?:years?|yrs?)", experience or "", re.I)
    return int(m.group(1)) if m else None
