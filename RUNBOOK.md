# Runbook: Conferences

This board uses the shared STEMEd+ pipeline. For how every board works and the common fixes, see the [stemedplus-theme runbook](https://github.com/stemedplus/stemedplus-theme/blob/main/RUNBOOK.md).

| | |
|---|---|
| **Site** | stemedplus.github.io/stemed-conferences |
| **Repository** | stemedplus/stemed-conferences |
| **Updates** | Daily at 10:23 UTC, on push, and by hand (`update.yml`) |
| **Listings** | One YAML file per conference series in `conferences/`, checked against `schema/conference.schema.json` |
| **Check / build** | `python -m stemed_conferences --validate`, then `python -m stemed_conferences --out output` |
| **Add** | **Suggest a conference** issue form; a maintainer checks the sponsor and adds the **approved** label, and `add-conference.yml` adds the listing |
| **Fix** | **Update a conference** issue form, edited by hand |

**Adding a suggested conference (including ones sent by email):**

1. If it came through the stemedplus.org contact form (written with **What to Send Us**), open **Add a conference from the contact form (editors)** and paste only the message, from "Suggest a conference or new dates" to the end. Leave out the sender's name and email: issues are public. If it came some other way, fill in **Suggest a conference** yourself.
2. Check the sponsor's own pages (see CONTRIBUTING.md, "Before you add a meeting"). If it doesn't qualify, close the issue with a short reason.
3. Add the **approved** label. Within a minute or two the workflow writes `conferences/<name>.yml` (or adds the meeting to the series' file), checks every listing, commits it, closes the issue, and publishes the board.
4. If the issue gets a "Not added yet" reply, edit the issue as it says, then remove and add **approved** again.

The workflow copies the form's answers only; it never visits the sponsor's site. Check the new file the next time you look at the board.

**Routine check:** the site footer's "For maintainers" box lists files to re-check: any not checked in 180 days, and any meeting with announced (not official) dates starting within 120 days. Check those each month.

Past meetings drop off and past deadlines are marked automatically. The date each meeting was first listed carries over for the RSS feed.

_Written November 2026. Review with the yearly December review._
