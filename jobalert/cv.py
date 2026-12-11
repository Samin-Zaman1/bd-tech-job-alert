"""Reads a CV and works out what the search needs: your skills, roughly how many years you've
worked, your level, and which roles fit. Everything runs on your computer; nothing is sent anywhere.

    .txt   read as is
    .docx  read with the standard library
    .pdf   needs pypdf (py -m pip install pypdf); scanned PDFs (images) have no text to read
Anything else, or a PDF without pypdf: paste the CV's text instead.

    py -m jobalert.cv path/to/cv.pdf        # print what it finds
"""

import datetime as dt
import io
import re
import sys
import zipfile
from pathlib import Path

from jobalert.profile import catalog


class CVError(ValueError):
    pass


# --------------------------------------------------------------------------- #
# Text
# --------------------------------------------------------------------------- #

def read_text(data, filename):
    """The CV's text from its file contents (bytes) and name."""
    ext = Path(filename or "").suffix.lower()
    if ext in (".txt", ".md", ""):
        return data.decode("utf-8", errors="replace")
    if ext == ".docx":
        return _docx_text(data)
    if ext == ".pdf":
        return _pdf_text(data)
    if ext == ".doc":
        raise CVError("Old .doc files can't be read: save it as .docx or PDF, or paste the text")
    raise CVError(f"Can't read {ext} files: use PDF, DOCX or TXT, or paste the text")


def _docx_text(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError):
        raise CVError("That doesn't look like a Word (.docx) file")
    xml = re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    import html
    return html.unescape(text)


def _pdf_text(data):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise CVError("Reading PDFs needs pypdf: run  py -m pip install pypdf  then try again, or paste the text")
    try:
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    except Exception as exc:
        raise CVError(f"Couldn't read that PDF ({exc}); try another copy, or paste the text")
    if len(text.strip()) < 50:
        raise CVError("That PDF has almost no text (a scan or image?): paste the CV's text instead")
    return text


# --------------------------------------------------------------------------- #
# Skills
# --------------------------------------------------------------------------- #

def find_skills(text):
    """[(skill id, times mentioned)], most-mentioned first."""
    found = []
    for sid, s in catalog()["skills"].items():
        n = len(re.findall(s["pattern"], text, re.I))
        if n:
            found.append((sid, n))
    return sorted(found, key=lambda x: -x[1])


# --------------------------------------------------------------------------- #
# Years of experience: date ranges in the experience section, overlaps counted once
# --------------------------------------------------------------------------- #

MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DATE = rf"(?:{_MONTH}\s*[',]?\s*\d{{2,4}}|\d{{1,2}}\s*[/.-]\s*\d{{4}}|\d{{4}})"
_NOW = r"(?:present|current(?:ly)?|now|to ?date|ongoing|till date)"
_RANGE = re.compile(rf"({_DATE})\s*(?:-|–|—|to|till|until)\s*({_DATE}|{_NOW})", re.I)
_STATED = re.compile(r"\b(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:\w+\s+){0,3}experience", re.I)

HEADING = re.compile(r"^\s*(?:[A-Z][A-Za-z &/]{2,40}|[A-Z &/]{3,40})\s*:?\s*$")
EXPERIENCE = re.compile(r"\b(experience|employment|work history|career history|professional background|internships?)\b", re.I)
OTHER = re.compile(r"\b(education|academic|qualifications?|skills?|projects?|certifications?|training|courses?|"
                   r"awards?|achievements?|publications?|references?|languages?|interests?|hobbies|summary|"
                   r"objective|profile|contact|personal|activities|volunteer\w*)\b", re.I)
SCHOOL = re.compile(r"\b(b\.?sc|m\.?sc|bachelor|master|diploma|degree|university|college|school|hsc|ssc|"
                    r"a[- ]levels?|o[- ]levels?|cgpa|gpa|institute of)\b", re.I)


def _month(text, today):
    """(year, month) for a date like "Jan 2023", "01/2023", "Mar'22" or "2023"; None if it isn't one."""
    t = text.strip().lower()
    if re.fullmatch(_NOW, t, re.I):
        return today.year, today.month
    m = re.match(rf"({_MONTH})\s*[',]?\s*(\d{{2,4}})", t, re.I)
    if m:
        year = int(m.group(2))
        return (year + 2000 if year < 100 else year), MONTHS[m.group(1)[:3]]
    m = re.match(r"(\d{1,2})\s*[/.-]\s*(\d{4})", t)
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(2)), int(m.group(1))
    m = re.fullmatch(r"\d{4}", t)
    if m:
        return int(t), 1
    return None


def experience_section(text):
    """The lines under an Experience / Employment heading, up to the next other heading. Empty if
    the CV has no such heading."""
    out, inside = [], False
    for line in text.splitlines():
        if HEADING.match(line) and len(line.split()) <= 5:
            if EXPERIENCE.search(line):
                inside = True
                continue
            if OTHER.search(line):
                inside = False
                continue
        if inside:
            out.append(line)
    return "\n".join(out)


def years_of_experience(text, today=None):
    """Roughly how many years you've worked, from the date ranges of your jobs (overlapping jobs
    counted once), or None if the CV has none. Without an Experience heading, ranges on lines
    about schools and degrees are left out."""
    today = today or dt.date.today()
    section = experience_section(text)
    lines = section.splitlines() if section.strip() else [l for l in text.splitlines() if not SCHOOL.search(l)]
    spans = []
    for line in lines:
        for a, b in _RANGE.findall(line):
            start, end = _month(a, today), _month(b, today)
            if not start or not end or not (1980 <= start[0] <= today.year):
                continue
            s, e = start[0] * 12 + start[1], end[0] * 12 + end[1]
            if 0 <= e - s <= 40 * 12:
                spans.append((s, e + 1))  # inclusive of the last month
    if not spans:
        stated = [float(x) for x in _STATED.findall(text) if float(x) < 40]
        return max(stated) if stated else None
    spans.sort()
    months, cur_s, cur_e = 0, *spans[0]
    for s, e in spans[1:]:
        if s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            months += cur_e - cur_s
            cur_s, cur_e = s, e
    months += cur_e - cur_s
    return round(months / 12, 1)


def level_for(years):
    if years is None or years < 1:
        return "fresher"
    return "junior" if years < 3 else "mid" if years < 5 else "senior"


# --------------------------------------------------------------------------- #
# Roles
# --------------------------------------------------------------------------- #

def suggest_roles(text, skills, limit=3):
    """[(role id, score)] that fit the CV best: job titles you've held count most, then the
    role's core skills you have (each once, plus a little for how often it's mentioned)."""
    have = dict(skills)
    scores = []
    for rid, r in catalog()["roles"].items():
        score = sum(2 + min(have[s], 5) * 0.2 for s in r["core_skills"] if s in have)
        titles = len(re.findall(r["strong_title"], text, re.I))
        score += min(titles, 4) * 3
        if score:
            scores.append((rid, round(score, 1)))
    scores.sort(key=lambda x: -x[1])
    if scores:  # keep only roles reasonably close to the best one
        best = scores[0][1]
        scores = [s for s in scores if s[1] >= best * 0.45]
    return scores[:limit]


def analyze(text, today=None):
    """Everything the profile needs from a CV's text."""
    text = text or ""
    if len(text.strip()) < 30:
        raise CVError("That's too little text to read as a CV")
    skills = find_skills(text)
    years = years_of_experience(text, today)
    return {"skills": [s for s, _ in skills], "skill_counts": dict(skills), "years": years,
            "level": level_for(years), "roles": [r for r, _ in suggest_roles(text, skills)],
            "role_scores": dict(suggest_roles(text, skills))}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    path = Path(sys.argv[1])
    try:
        result = analyze(read_text(path.read_bytes(), path.name))
    except CVError as exc:
        print(exc)
        sys.exit(1)
    cat = catalog()
    print(f"Years of experience: {result['years']}  ->  level: {result['level']}")
    print("Roles that fit: " + ", ".join(f"{cat['roles'][r]['name']} ({result['role_scores'][r]})" for r in result["roles"]))
    print("Skills: " + ", ".join(f"{cat['skills'][s]['name']} ×{result['skill_counts'][s]}" for s in result["skills"]))


if __name__ == "__main__":
    main()
