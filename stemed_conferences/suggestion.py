"""Turn an approved "Suggest a conference" issue into a listing in conferences/.

A maintainer checks the sponsor's pages, then adds the "approved" label to the issue. The workflow
.github/workflows/add-conference.yml runs this module on the issue's text: it writes
conferences/<name>.yml (or adds the meeting to the series' file if there is one), and writes the reply
for the issue. If something the board needs is missing or unreadable, it writes nothing and the reply
says what to fix.

Nothing here visits a website: the maintainer checks the sponsor; this only copies the form's answers.

    python -m stemed_conferences.suggestion --issue-body-env ISSUE_BODY --issue 9 --reply reply.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

import yaml

from .disciplines import DISCIPLINES
from .listings import FOLDER

NO_RESPONSE = "_No response_"
KINDS = {"Education conference": "education", "Discipline meeting with education sessions": "track"}
FREQUENCIES = ("annual", "twice a year", "biennial", "quadrennial", "irregular")
EVERY = {"annual": "Meets every year", "twice a year": "Meets twice a year", "biennial": "Meets every two years",
         "quadrennial": "Meets every four years", "irregular": "Meets irregularly"}
FORMATS = ("in person", "hybrid", "online")
BOARD = "https://stemedplus.github.io/stemed-conferences/"


def sections(body: str) -> dict[str, str]:
    """The answers of a GitHub issue form, by heading: '### Meeting name' -> 'NARST ...'."""
    answers: dict[str, str] = {}
    for block in re.split(r"^### ", body or "", flags=re.M)[1:]:
        heading, _, value = block.partition("\n")
        value = value.strip()
        answers[heading.strip()] = "" if value == NO_RESPONSE else value
    return answers


#: The labels What to Send Us writes (stemed-start-here, site/send-us/topics.js), when they differ from the
#: GitHub form's headings. The rest are the same, so one reader handles both.
CONTACT_LABELS = {"Short name or acronym": "Short name or acronym, if any",
                  "Proposal or abstract deadline": "Proposal or abstract deadline, if announced",
                  "Travel awards, scholarships, or stipends": "Travel awards, scholarships, or stipends, if any",
                  "Disciplines": "Disciplines (leave blank if it covers all STEM+ fields)",
                  "When it usually meets": "When it usually meets (optional)",
                  "Next meeting starts": "Next meeting starts, if announced"}
CONTACT_KNOWN = set(CONTACT_LABELS) | {
    "Meeting name", "Society, association, or agency that runs or funds it", "Run or funded by",
    "Link to the society's or agency's own page about the meeting", "Link to the meeting page, if different",
    "One-sentence summary", "How often it meets", "Next meeting ends", "City", "Country", "Format",
    "Are these dates on the meeting's own page?", "Type of meeting"}
CONTACT_HEADING = "The message from the contact form"
FREQUENCY_WORDS = {"every year": "annual", "yearly": "annual", "annually": "annual", "twice": "twice a year",
                   "every two years": "biennial", "every other year": "biennial", "every four years": "quadrennial"}


def from_contact_form(message: str) -> dict[str, str]:
    """The 'Label: value' lines of a pasted contact-form message, as if they were the GitHub form's answers.
    A line without a known label continues the answer above it (a summary can run over several lines)."""
    answers: dict[str, str] = {}
    last = None
    for line in (message or "").splitlines():
        label, sep, value = line.partition(":")
        if sep and label.strip() in CONTACT_KNOWN:
            last = CONTACT_LABELS.get(label.strip(), label.strip())
            answers[last] = value.strip()
        elif last and line.strip():
            answers[last] += " " + line.strip()
    if "Disciplines (leave blank if it covers all STEM+ fields)" in answers:
        names = [n.strip() for n in re.split(r"[,;]", answers["Disciplines (leave blank if it covers all STEM+ fields)"]) if n.strip()]
        answers["Disciplines (leave blank if it covers all STEM+ fields)"] = "\n".join(f"- [x] {n}" for n in names)
    return answers


def ticked(value: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"^- \[[xX]\] (.+)$", value or "", flags=re.M)]


def _answer(answers: dict[str, str], *starts: str) -> str:
    """The answer whose heading starts with any of these words (headings carry hints in parentheses)."""
    for heading, value in answers.items():
        if any(heading.lower().startswith(start.lower()) for start in starts):
            return value
    return ""


def _date(value: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(value.strip())
    except (ValueError, AttributeError):
        return None


def _url(value: str) -> str:
    value = (value or "").strip()
    return value if re.match(r"^https?://\S+$", value) else ""


def slug_for(name: str, short: str = "") -> str:
    """A file name for the series: the short name, or the name without years and edition numbers."""
    text = short or name
    text = re.sub(r"\b(19|20)\d\d\b|\b\d+(st|nd|rd|th)\b", " ", text, flags=re.I)
    text = text.replace("&", " and ")
    words = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(words)[:60].strip("-") or "conference"


def build(body: str, today: dt.date) -> tuple[str, dict, dict | None, list[str], list[str]]:
    """From the issue's text: (slug, series fields, next meeting or None, problems, notes for the reply)."""
    a = sections(body)
    if CONTACT_HEADING in a:
        a = from_contact_form(a[CONTACT_HEADING])
    problems: list[str] = []
    notes: list[str] = []

    name = _answer(a, "Meeting name")
    sponsor = _answer(a, "Society, association, or agency")
    sponsor_type = _answer(a, "Run or funded by")
    kind_text = _answer(a, "Type of meeting").strip()
    kind = next((code for label, code in KINDS.items() if kind_text.lower().startswith(label.lower()[:12])), "")
    if not kind and kind_text.lower().startswith("field"):
        kind = "field"
    sponsor_type = next((t for t in ("US society", "International society", "US federal agency")
                         if sponsor_type.strip().lower() == t.lower()), sponsor_type)
    url = _url(_answer(a, "Link to the meeting page")) or _url(_answer(a, "Link to the society"))
    frequency = _answer(a, "How often it meets").strip().lower().rstrip(".")
    frequency = next((code for words, code in FREQUENCY_WORDS.items() if words in frequency), frequency) \
        if frequency not in FREQUENCIES else frequency
    summary = _answer(a, "One-sentence summary").strip()
    schedule = _answer(a, "When it usually meets").strip()
    short = _answer(a, "Short name").strip()
    travel = _answer(a, "Travel awards").strip()

    if not name:
        problems.append("**Meeting name** is empty.")
    if not sponsor:
        problems.append("**Society, association, or agency** is empty.")
    if sponsor_type not in ("US society", "International society", "US federal agency"):
        problems.append("**Run or funded by** must be US society, International society, or US federal agency.")
    if not kind:
        problems.append("**Type of meeting** is missing.")
    if not url:
        problems.append("No link starting with https:// for the meeting or the sponsor's page.")
    if frequency not in FREQUENCIES:
        problems.append(f"**How often it meets** must be one of: {', '.join(FREQUENCIES)} (it says “{frequency or 'nothing'}”).")
    if len(summary) < 10:
        problems.append("**One-sentence summary** is missing. Add one sentence, in your own words, about what the meeting is.")

    disciplines = []
    for label in ticked(_answer(a, "Disciplines")):
        plain = re.sub(r"\s*\(.*\)$", "", label).strip()
        if plain in DISCIPLINES:
            disciplines.append(plain)
        else:
            problems.append(f"Unknown discipline: {label}.")

    meeting = None
    start, end = _date(_answer(a, "Next meeting starts")), _date(_answer(a, "Next meeting ends"))
    city, country = _answer(a, "City").strip(), _answer(a, "Country").strip()
    if start or end or city:
        if not start:
            problems.append("**Next meeting starts** must be a date written YYYY-MM-DD.")
        if not end:
            problems.append("**Next meeting ends** must be a date written YYYY-MM-DD (the same day for a one-day meeting).")
        if start and end and end < start:
            problems.append("The next meeting ends before it starts.")
        if not city or not country:
            problems.append("The next meeting needs a **City** and a **Country** (write Online for both if it is online).")
        if start and end and city and country:
            meeting = {"name": name if re.search(rf"\b{start.year}\b", name) else f"{short or name} {start.year}",
                       "start": start.isoformat(), "end": end.isoformat(), "city": city, "country": country}
            fmt = _answer(a, "Format").strip().lower()
            if fmt in FORMATS:
                meeting["format"] = fmt
            meeting["url"] = _url(_answer(a, "Link to the meeting page")) or url
            meeting["dates_source"] = "announced" if _answer(a, "Are these dates").lower().startswith("announced") else "official"
            deadline_text = _answer(a, "Proposal or abstract deadline").strip()
            deadline = _date(deadline_text)
            if deadline:
                meeting["deadlines"] = [{"label": "Proposals due", "date": deadline.isoformat(), "kind": "proposal"}]
            elif deadline_text:
                notes.append(f"The proposal deadline (“{deadline_text}”) is not a YYYY-MM-DD date, so it was left out.")
    else:
        notes.append("No meeting dates were given, so the board lists the series without a next meeting.")

    if not schedule and frequency in FREQUENCIES:
        schedule = EVERY[frequency] + (f"; the next meeting is in {start:%B %Y}." if start else ".")

    series = {"name": name}
    if short:
        series["short"] = short
    series.update({"sponsors": [sponsor], "sponsor_type": sponsor_type, "kind": kind})
    if disciplines:
        series["disciplines"] = disciplines
    series.update({"url": url, "frequency": frequency, "schedule": schedule})
    if travel:
        series["travel_support"] = travel
    series.update({"summary": summary, "checked": today.isoformat(), "meetings": [meeting] if meeting else []})
    return slug_for(name, short), series, meeting, problems, notes


def save(slug: str, series: dict, meeting: dict | None, folder: Path = FOLDER) -> tuple[Path, str]:
    """Write the listing: a new file, or the new meeting added to the series' existing file."""
    path = folder / f"{slug}.yml"
    if not path.exists():
        path.write_text(yaml.safe_dump(series, sort_keys=False, allow_unicode=True, width=1000), encoding="utf-8")
        return path, "added"
    existing = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not meeting or any(m.get("start") == meeting["start"] for m in existing.get("meetings", [])):
        return path, "unchanged"
    existing.setdefault("meetings", []).append(meeting)
    existing["checked"] = series["checked"]
    path.write_text(yaml.safe_dump(existing, sort_keys=False, allow_unicode=True, width=1000), encoding="utf-8")
    return path, "meeting added"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--issue-body-env", default="ISSUE_BODY", help="environment variable holding the issue's text")
    parser.add_argument("--issue", required=True)
    parser.add_argument("--reply", required=True, type=Path)
    parser.add_argument("--folder", type=Path, default=FOLDER)
    args = parser.parse_args(argv)

    slug, series, meeting, problems, notes = build(os.environ.get(args.issue_body_env, ""), dt.date.today())
    outputs = os.environ.get("GITHUB_OUTPUT")
    if problems:
        args.reply.write_text("**Not added yet.** The listing needs a few fixes first:\n\n"
                              + "\n".join(f"- {p}" for p in problems)
                              + "\n\nEdit the issue (the ⋯ menu on its first post, then **Edit**), fix these, then "
                                "remove and add the **approved** label again.\n", encoding="utf-8")
        result = "problems"
    else:
        path, result = save(slug, series, meeting, args.folder)
        lines = {"added": f"**Added** as `conferences/{path.name}`.",
                 "meeting added": f"**Added** the next meeting to `conferences/{path.name}`.",
                 "unchanged": f"`conferences/{path.name}` already lists this meeting, so nothing changed."}[result]
        if result != "unchanged":
            lines += f" It shows on the [conference board]({BOARD}) in a few minutes."
        args.reply.write_text(lines + "".join(f"\n\n{n}" for n in notes) + "\n", encoding="utf-8")
    if outputs:
        with open(outputs, "a", encoding="utf-8") as out:
            out.write(f"result={result}\nfile=conferences/{slug}.yml\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
