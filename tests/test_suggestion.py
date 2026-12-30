import datetime as dt
import tempfile
import unittest
from pathlib import Path

import yaml

from stemed_conferences import listings, suggestion

TODAY = dt.date(2026, 12, 30)

FORM = """### Meeting name

ICBL & ISET 2027 Joint Conference

### Short name or acronym, if any

ICBL–ISET

### Society, association, or agency that runs or funds it

Hong Kong Society for Multimedia and Image Computing (HKSMIC)

### Run or funded by

International society

### Link to the society's or agency's own page about the meeting

https://hksmic.org.hk/icbl/2027/

### Link to the meeting page, if different

_No response_

### One-sentence summary

A meeting on blended learning and educational technology.

### How often it meets

annual

### When it usually meets (optional)

_No response_

### Next meeting starts, if announced

2027-08-02

### Next meeting ends

2027-08-05

### City

Hong Kong

### Country

China

### Format

_No response_

### Are these dates on the meeting's own page?

official: yes, on the meeting's page

### Proposal or abstract deadline, if announced

usually in March

### Travel awards, scholarships, or stipends, if any

_No response_

### Type of meeting

Education conference

### Disciplines (leave blank if it covers all STEM+ fields)

- [ ] Agriculture
- [x] Computing
- [x] History & Philosophy of Science (including history of medicine and science and technology studies)
- [x] Learning Science

### Sponsor check

- [x] The society, association, or agency named above runs or funds this meeting, as its own pages show.
"""


class SuggestionTests(unittest.TestCase):
    def test_form_becomes_a_valid_listing(self):
        slug, series, meeting, problems, notes = suggestion.build(FORM, TODAY)
        self.assertEqual(problems, [])
        self.assertEqual(slug, "icbl-iset")
        self.assertEqual(series["disciplines"], ["Computing", "History & Philosophy of Science", "Learning Science"])
        self.assertEqual(series["kind"], "education")
        self.assertEqual(series["schedule"], "Meets every year; the next meeting is in August 2027.")
        self.assertEqual(meeting["name"], "ICBL & ISET 2027 Joint Conference")
        self.assertEqual(meeting["url"], "https://hksmic.org.hk/icbl/2027/")
        self.assertEqual(meeting["dates_source"], "official")
        self.assertNotIn("deadlines", meeting)
        self.assertTrue(any("not a YYYY-MM-DD date" in n for n in notes))
        with tempfile.TemporaryDirectory() as tmp:
            path, result = suggestion.save(slug, series, meeting, Path(tmp))
            self.assertEqual(result, "added")
            entries, problems = listings.load(Path(tmp))
            self.assertEqual(problems, [])

    def test_existing_series_gets_the_new_meeting_once(self):
        slug, series, meeting, _, _ = suggestion.build(FORM, TODAY)
        with tempfile.TemporaryDirectory() as tmp:
            old = dict(series, meetings=[dict(meeting, name="ICBL–ISET 2026", start="2026-07-01", end="2026-07-03")])
            (Path(tmp) / f"{slug}.yml").write_text(yaml.safe_dump(old, sort_keys=False), encoding="utf-8")
            self.assertEqual(suggestion.save(slug, series, meeting, Path(tmp))[1], "meeting added")
            self.assertEqual(suggestion.save(slug, series, meeting, Path(tmp))[1], "unchanged")
            data = yaml.safe_load((Path(tmp) / f"{slug}.yml").read_text(encoding="utf-8"))
            self.assertEqual([m["start"] for m in data["meetings"]], ["2026-07-01", "2027-08-02"])

    def test_missing_answers_are_reported_not_guessed(self):
        old_form = FORM.replace("annual", "_No response_").replace(
            "A meeting on blended learning and educational technology.", "_No response_").replace("2027-08-05", "August 5")
        _, _, meeting, problems, _ = suggestion.build(old_form, TODAY)
        self.assertIsNone(meeting)
        self.assertTrue(any("How often it meets" in p for p in problems))
        self.assertTrue(any("One-sentence summary" in p for p in problems))
        self.assertTrue(any("Next meeting ends" in p for p in problems))

    def test_series_without_dates_and_slugs(self):
        no_dates = FORM.replace("2027-08-02", "_No response_").replace("2027-08-05", "_No response_") \
                       .replace("Hong Kong\n", "_No response_\n").replace("### Country\n\nChina", "### Country\n\n_No response_")
        _, series, meeting, problems, notes = suggestion.build(no_dates, TODAY)
        self.assertEqual(problems, [])
        self.assertIsNone(meeting)
        self.assertEqual(series["meetings"], [])
        self.assertEqual(series["schedule"], "Meets every year.")
        self.assertEqual(suggestion.slug_for("20th Annual Meeting of the Society for X & Y 2027"), "annual-meeting-of-the-society-for-x-and-y")


if __name__ == "__main__":
    unittest.main()


CONTACT = """### The message from the contact form

Suggest a conference or new dates
Meeting name: ICBL & ISET 2027 Joint Conference
Short name or acronym: ICBL–ISET
Society, association, or agency that runs or funds it: Hong Kong Society for Multimedia and Image Computing (HKSMIC)
Run or funded by: international society
Link to the society's or agency's own page about the meeting: https://hksmic.org.hk/icbl/2027/
One-sentence summary: A meeting on blended learning
and educational technology: theory and practice.
How often it meets: every year
Next meeting starts: 2027-08-02
Next meeting ends: 2027-08-05
City: Hong Kong
Country: China
Format: In person
Proposal or abstract deadline: 2027-03-15
Type of meeting: Education conference
Disciplines: Computing, Learning Science

### Sponsor check

- [x] I removed the sender's name and email from the message.
"""


class ContactFormTests(unittest.TestCase):
    def test_pasted_contact_form_message_becomes_the_same_listing(self):
        slug, series, meeting, problems, _ = suggestion.build(CONTACT, TODAY)
        self.assertEqual(problems, [])
        self.assertEqual(slug, "icbl-iset")
        self.assertEqual(series["sponsor_type"], "International society")
        self.assertEqual(series["frequency"], "annual")
        self.assertEqual(series["summary"], "A meeting on blended learning and educational technology: theory and practice.")
        self.assertEqual(series["disciplines"], ["Computing", "Learning Science"])
        self.assertEqual(meeting["format"], "in person")
        self.assertEqual(meeting["deadlines"], [{"label": "Proposals due", "date": "2027-03-15", "kind": "proposal"}])
        with tempfile.TemporaryDirectory() as tmp:
            suggestion.save(slug, series, meeting, Path(tmp))
            self.assertEqual(listings.load(Path(tmp))[1], [])

    def test_contact_form_problems_are_reported(self):
        broken = CONTACT.replace("How often it meets: every year\n", "").replace("2027-08-05", "Aug 5")
        _, _, _, problems, _ = suggestion.build(broken, TODAY)
        self.assertTrue(any("How often it meets" in p for p in problems))
        self.assertTrue(any("Next meeting ends" in p for p in problems))
