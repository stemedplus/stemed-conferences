"""A page of its own for each upcoming meeting, and the list written into index.html, so search
engines and link previews see every meeting without running the page's script.

Each meeting page (meetings/<series>-<start date>.html) carries the meeting's dates, place,
deadlines and a link to its own website, plus schema.org Event data, which lets Google show it as
an event. The board's index.html gets the same meetings as a plain list inside #list; the
page's script replaces that list with the searchable one as soon as it runs.
"""
import datetime as dt
import html
import json
import re
from pathlib import Path
from typing import List

BAND = re.compile(r'<div class="sp-bar"><div class="sp-in">.*?</nav>(?:<a class="sp-login"[^>]*>Log [iI]n</a>)?</div></div>',
                  re.S)
FOOTER = re.compile(r'<footer class="sp-footer">.*?</footer>', re.S)
EMPTY_LIST = '<ol id="list" class="list"></ol>'
SHARE_IMAGE = "https://stemedplus.github.io/stemed-start-here/home/share/stemed-conferences.png"
MODE = {"online": "https://schema.org/OnlineEventAttendanceMode",
        "hybrid": "https://schema.org/MixedEventAttendanceMode"}

STYLE = """
  body { margin:0; font:16px/1.6 Manrope, system-ui, sans-serif; color:#1d2433; background:#f7f8fa; }
  .wrap { max-width:820px; margin:0 auto; padding:28px 20px 48px; }
  .crumb { font-size:15px; margin:0 0 12px; } .crumb a { color:#014704; font-weight:700; }
  h1 { margin:0 0 6px; font-size:clamp(26px,4vw,36px); line-height:1.15; }
  .when { margin:0 0 18px; font-size:18px; font-weight:700; color:#3a463a; }
  .card { background:#fff; border:1px solid #d3e3d3; border-radius:16px; padding:18px 22px; margin:0 0 16px; }
  .card h2 { margin:0 0 8px; font-size:19px; }
  dl { display:grid; grid-template-columns:max-content 1fr; gap:4px 16px; margin:0; }
  dt { font-weight:700; color:#4a564a; } dd { margin:0; }
  ul { margin:0; padding-left:20px; } .passed { color:#6b736b; text-decoration:line-through; }
  .btns { display:flex; flex-wrap:wrap; gap:10px; margin:18px 0 0; }
  .btns a { display:inline-block; padding:11px 20px; border-radius:999px; font-weight:800; text-decoration:none;
            border:2px solid #014704; background:#014704; color:#fff; }
  .btns a.alt { background:#fff; color:#014704; }
"""


def page_name(meeting: dict) -> str:
    """meeting:aapt:2027-01-09 -> aapt-2027-01-09.html"""
    _, slug, start = meeting["id"].split(":", 2)
    return f"{slug}-{start}.html"


def nice_date(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def date_range(m: dict) -> str:
    s, e = dt.date.fromisoformat(m["start"]), dt.date.fromisoformat(m["end"])
    if s == e:
        return nice_date(m["start"])
    if (s.year, s.month) == (e.year, e.month):
        return f"{s.strftime('%B')} {s.day}–{e.day}, {s.year}"
    if s.year == e.year:
        return f"{s.strftime('%B')} {s.day} – {e.strftime('%B')} {e.day}, {s.year}"
    return f"{nice_date(m['start'])} – {nice_date(m['end'])}"


def place(m: dict) -> str:
    if m.get("format") == "online":
        return "Online"
    where = ", ".join(x for x in (m.get("city", ""), m.get("country", "")) if x)
    return where + (" and online" if m.get("format") == "hybrid" else "")


def describe(m: dict) -> str:
    text = f"{date_range(m)}, {place(m)}. {m.get('summary', '')}".strip()
    return text if len(text) <= 160 else text[:157].rsplit(" ", 1)[0] + "…"


def event_data(m: dict, page_url: str) -> dict:
    data = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": m["name"],
        "startDate": m["start"],
        "endDate": m["end"],
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": MODE.get(m.get("format"), "https://schema.org/OfflineEventAttendanceMode"),
        "url": m["url"],
        "mainEntityOfPage": page_url,
        "image": [SHARE_IMAGE],
    }
    if m.get("summary"):
        data["description"] = m["summary"]
    places = []
    if m.get("format") != "online":
        address = {"@type": "PostalAddress", "addressLocality": m.get("city", ""), "addressCountry": m.get("country", "")}
        places.append({"@type": "Place", "name": m.get("venue") or m.get("city", ""), "address": address})
    if m.get("format") in ("online", "hybrid"):
        places.append({"@type": "VirtualLocation", "url": m["url"]})
    data["location"] = places[0] if len(places) == 1 else places
    if m.get("sponsors"):
        data["organizer"] = [{"@type": "Organization", "name": s} for s in m["sponsors"]]
    return data


def shared_parts(index_html: str):
    """The STEMEd+ band and footer from the board's own page, with the logo path made to work one
    folder down. Either is "" if the page has none."""
    band = BAND.search(index_html)
    foot = FOOTER.search(index_html)
    band = band.group(0).replace('src="stemedplus-commons-logo-white.png"', 'src="../stemedplus-commons-logo-white.png"') if band else ""
    return band, foot.group(0) if foot else ""


def render_meeting(m: dict, base_url: str, band: str, foot: str) -> str:
    e = html.escape
    url = f"{base_url}meetings/{page_name(m)}"
    title = f"{m['name']} · STEMEd+ Conferences"
    desc = describe(m)
    rows = [("When", date_range(m)), ("Where", place(m))]
    if m.get("venue"):
        rows.append(("Venue", m["venue"]))
    if m.get("sponsors"):
        rows.append(("Run by", ", ".join(m["sponsors"])))
    if m.get("disciplines"):
        rows.append(("Fields", ", ".join(m["disciplines"])))
    if m.get("travel_support"):
        rows.append(("Travel support", "Offered" + (f": {m['funding_note']}" if m.get("funding_note") else "")))
    details = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in rows)
    deadlines = "".join(
        f'<li{" class=\"passed\"" if d["passed"] else ""}>{e(d["label"])}: {e(nice_date(d["date"]))}'
        f'{" (" + e(d["note"]) + ")" if d.get("note") else ""}</li>' for d in m.get("deadlines", []))
    about = f'<div class="card"><h2>About</h2><p>{e(m["summary"])}</p></div>' if m.get("summary") else ""
    dl_card = f'<div class="card"><h2>Deadlines</h2><ul>{deadlines}</ul></div>' if deadlines else ""
    note = f'<p>{e(m["note"])}</p>' if m.get("note") else ""
    ld = json.dumps(event_data(m, url), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="STEMEd+ Commons">
<meta property="og:title" content="{e(m['name'])}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{SHARE_IMAGE}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="../stemedplus-theme.css">
<style>{STYLE}</style>
<script type="application/ld+json">{ld}</script>
</head>
<body>
{band}
<main class="wrap">
<p class="crumb"><a href="../">← All STEMEd+ Conferences</a></p>
<h1>{e(m['name'])}</h1>
<p class="when">{e(date_range(m))} · {e(place(m))}</p>
<div class="card"><dl>{details}</dl>{note}</div>
{about}
{dl_card}
<div class="btns"><a href="{e(m['url'])}" rel="noopener">Meeting website</a><a class="alt" href="../">More conferences</a></div>
</main>
{foot}
</body>
</html>
"""


def static_list(meetings: List[dict]) -> str:
    e = html.escape
    items = "".join(
        f'<li class="item"><a href="meetings/{page_name(m)}">{e(m["name"])}</a> · {e(date_range(m))} · {e(place(m))}</li>'
        for m in meetings)
    return f'<ol id="list" class="list">{items}</ol>'


def write(out: Path, meetings: List[dict], series: List[dict], base_url: str, index_html: str) -> str:
    """Write meetings/*.html and return index_html with the list filled in."""
    band, foot = shared_parts(index_html)
    summaries = {s["series"]: s.get("summary", "") for s in series}
    meetings = [dict(m, summary=m.get("summary") or summaries.get(m.get("series"), "")) for m in meetings]
    folder = out / "meetings"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.html"):
        old.unlink()
    for m in meetings:
        (folder / page_name(m)).write_text(render_meeting(m, base_url, band, foot), encoding="utf-8")
    if EMPTY_LIST in index_html:
        index_html = index_html.replace(EMPTY_LIST, static_list(meetings), 1)
    return index_html
