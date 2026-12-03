import json
import re
import tempfile
import unittest
from pathlib import Path

from stemed_conferences import pages

MEETING = {"id": "meeting:aapt:2027-01-09", "series": "aapt", "name": "AAPT Winter Meeting", "start": "2027-01-09",
           "end": "2027-01-11", "city": "New Orleans, Louisiana", "country": "USA", "venue": "Hilton", "format": "hybrid",
           "url": "https://aapt.org/wm", "sponsors": ["AAPT"], "disciplines": ["Physics"], "note": "",
           "deadlines": [{"label": "Abstracts due", "date": "2026-09-04", "kind": "proposal", "note": "", "passed": True}]}
SERIES = [{"series": "aapt", "summary": "Physics teachers share teaching ideas."}]
INDEX = '<html><head></head><body><div class="sp-bar"><div class="sp-in"><img src="stemedplus-commons-logo-white.png"><nav>m</nav></div></div><ol id="list" class="list"></ol></body></html>'


class PagesTests(unittest.TestCase):
    def test_meeting_page_and_static_list(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            index = pages.write(out, [MEETING], SERIES, "https://stemedplus.github.io/stemed-conferences/", INDEX)
            self.assertIn('<a href="meetings/aapt-2027-01-09.html">AAPT Winter Meeting</a>', index)
            page = (out / "meetings" / "aapt-2027-01-09.html").read_text()
            self.assertIn('src="../stemedplus-commons-logo-white.png"', page)
            self.assertIn("January 9–11, 2027", page)
            data = json.loads(re.search(r'ld\+json">(.*?)</script>', page, re.S).group(1))
            self.assertEqual(data["@type"], "Event")
            self.assertEqual(data["eventAttendanceMode"], "https://schema.org/MixedEventAttendanceMode")
            self.assertEqual([p["@type"] for p in data["location"]], ["Place", "VirtualLocation"])
            self.assertEqual(data["description"], "Physics teachers share teaching ideas.")

    def test_old_pages_are_removed(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "meetings").mkdir()
            (out / "meetings" / "gone-2020-01-01.html").write_text("x")
            pages.write(out, [], SERIES, "https://x/", INDEX)
            self.assertEqual(list((out / "meetings").iterdir()), [])

    def test_date_ranges(self):
        self.assertEqual(pages.date_range({"start": "2027-06-30", "end": "2027-07-02"}), "June 30 – July 2, 2027")
        self.assertEqual(pages.date_range({"start": "2027-06-30", "end": "2027-06-30"}), "June 30, 2027")
