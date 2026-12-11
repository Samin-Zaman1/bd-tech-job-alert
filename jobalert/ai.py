"""Optional: ask Claude to read your CV and suggest what to add to your search.

Everything else in this tool works without it. This only runs when you ask for it, and only when
the `anthropic` package is installed (py -m pip install anthropic) and there's a Claude API key:
config.json -> ai.api_key, the ANTHROPIC_API_KEY environment variable, or a sign-in made with
`ant auth login`. Your CV text and chosen roles are sent to Anthropic's API; nothing else is.

What comes back are suggestions, never applied on their own:
    roles        catalog role ids your CV also fits
    skills       catalog skill ids the CV shows that the local reader missed
    keywords     job titles people with your CV are hired under in Bangladesh
    focus        two or three sentences on what to look for

    py -m jobalert.ai Resume.pdf --roles sqa      # prints the suggestions
"""

import argparse
import importlib.util
import json
import os
import sys

from jobalert.config import load_config
from jobalert.profile import catalog

MODEL = "claude-opus-5-5"
MAX_CV_CHARS = 60_000  # a CV longer than this is cut; real CVs are a few thousand characters


class AIError(Exception):
    """Shown to the user as is."""


def api_key(cfg):
    return ((cfg or {}).get("ai") or {}).get("api_key") or os.environ.get("ANTHROPIC_API_KEY") or ""


def available():
    """True when the SDK is installed. Whether a key or sign-in works is only known on first use."""
    return importlib.util.find_spec("anthropic") is not None


def _schema():
    cat = catalog()
    ids = lambda kind: sorted(cat[kind])
    return {
        "type": "object",
        "properties": {
            "roles": {"type": "array", "items": {"type": "string", "enum": ids("roles")}},
            "skills": {"type": "array", "items": {"type": "string", "enum": ids("skills")}},
            "keywords": {"type": "array", "items": {"type": "string"}},
            "focus": {"type": "string"},
        },
        "required": ["roles", "skills", "keywords", "focus"],
        "additionalProperties": False,
    }


def _prompt(cv_text, profile):
    cat = catalog()
    roles = "\n".join(f"- {r['id']}: {r['name']} ({r['description']})" for r in cat["roles"].values())
    chosen = ", ".join(cat["roles"][r]["name"] for r in profile.get("roles") or [] if r in cat["roles"]) or "none yet"
    known = ", ".join(cat["skills"][s]["name"] for s in profile.get("skills") or [] if s in cat["skills"]) or "none"
    return f"""This person is looking for a tech job in Bangladesh. A job-alert tool searches Bdjobs, LinkedIn,
skill.jobs, company career pages and remote boards for them, using keywords and title filters.

Roles they chose: {chosen}
Skills already found in their CV: {known}
Level: {profile.get('level') or 'unknown'}

Roles the tool knows:
{roles}

From the CV below, suggest:
- roles: other role ids from the list that this CV is a realistic fit for (not the ones already chosen).
  Leave it empty if none fit well.
- skills: skill ids the CV clearly shows that are not in the "already found" list.
- keywords: up to 10 job titles, as Bangladeshi employers write them in job posts, that someone with
  this CV would be hired under and that the chosen roles might miss. Titles only, no locations.
- focus: two or three plain sentences on what kind of job to look for and what in a post signals a good
  fit for this person. Address them as "you".

CV:
<cv>
{cv_text[:MAX_CV_CHARS]}
</cv>"""


def suggest(cv_text, profile, cfg=None):
    """Claude's suggestions for this CV and profile, as a dict (see the module docstring)."""
    if not (cv_text or "").strip():
        raise AIError("There's no CV text to read")
    try:
        import anthropic
    except ImportError:
        raise AIError("AI suggestions need the anthropic package: py -m pip install anthropic")
    key = api_key(cfg)
    client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # if a safety check declines, the API retries on another model
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": _schema()}},
            messages=[{"role": "user", "content": _prompt(cv_text, profile)}],
        )
    except anthropic.AuthenticationError:
        raise AIError("The Claude API key was refused. Check it in Settings, or run `ant auth login`.")
    except anthropic.PermissionDeniedError:
        raise AIError("This Claude API key isn't allowed to use the model.")
    except anthropic.RateLimitError:
        raise AIError("The Claude API is busy or your limit is reached. Try again later.")
    except anthropic.APIStatusError as e:
        raise AIError(f"The Claude API returned an error ({e.status_code}): {e.message}")
    except anthropic.APIConnectionError:
        raise AIError("Couldn't reach the Claude API. Check your internet connection.")
    except anthropic.AnthropicError as e:  # e.g. no key and no sign-in at all
        raise AIError(f"Claude API: {e}")
    if response.stop_reason == "refusal":
        raise AIError("Claude declined to read this CV.")
    if response.stop_reason == "max_tokens":
        raise AIError("Claude's answer was cut off. Try again.")
    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except ValueError:
        raise AIError("Claude's answer couldn't be read. Try again.")
    cat = catalog()
    chosen, known = set(profile.get("roles") or []), set(profile.get("skills") or [])
    return {
        "roles": [r for r in dict.fromkeys(data.get("roles") or []) if r in cat["roles"] and r not in chosen],
        "skills": [s for s in dict.fromkeys(data.get("skills") or []) if s in cat["skills"] and s not in known],
        "keywords": [k.strip() for k in dict.fromkeys(data.get("keywords") or []) if k.strip()][:10],
        "focus": (data.get("focus") or "").strip(),
    }


def apply(profile, suggestions, roles=True, skills=True, keywords=True):
    """The profile with the suggestions the user accepted added (nothing removed)."""
    p = dict(profile)
    add = lambda key, items: list(dict.fromkeys(list(p.get(key) or []) + list(items)))
    if roles:
        p["roles"] = add("roles", suggestions.get("roles") or [])
    if skills:
        p["skills"] = add("skills", suggestions.get("skills") or [])
    if keywords:
        p["extra_keywords"] = add("extra_keywords", suggestions.get("keywords") or [])
    return p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cv", help="your CV: .pdf, .docx or .txt")
    ap.add_argument("--roles", nargs="*", default=[])
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from jobalert import cv
    with open(args.cv, "rb") as f:
        text = cv.read_text(f.read(), args.cv)
    found = cv.analyze(text)
    profile = {"roles": args.roles or found["roles"][:1], "skills": found["skills"], "level": found["level"]}
    try:
        cfg = load_config()
    except Exception:
        cfg = {}
    try:
        print(json.dumps(suggest(text, profile, cfg), indent=2, ensure_ascii=False))
    except AIError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
