# How to update the dashboard

For lead organizers. Everything on the dashboard comes from one file, `data.json`. Change that file and the site updates itself in about a minute.

Dashboard: https://lucfbuch.github.io/academy-AI-DAY-2027/

## The easy way: ask Claude

Connect this repository to Claude (GitHub connector), then say what changed in plain words, for example:

- "Set Ester as owner of Photos and social post for Workshop 2"
- "Mark Lock time, room and address for Workshop 1 as in progress"
- "Mark Sign a case owner as done and add a news line: Deloitte signed as case owner"
- "Workshop 3 is 16:00 to 19:00 at SAP, Lyngby"

Ask Claude to change `data.json`, update the `updated` date and commit to `main`.

## By hand on GitHub

1. Open `data.json` in this repository and click the pencil.
2. Find the task (search for its title with Ctrl/Cmd+F).
3. Change the fields below, then press "Commit changes".
4. Set `updated` at the top of the file to today's date, so everyone can see the dashboard is fresh.

| What | Field | Example |
|---|---|---|
| Owner | `responsible` | `"responsible": ["Ester"]` (one name; use the name exactly as on the Team page) |
| Helpers | `helpers` | `"helpers": ["Laurits", "David"]` |
| Progress | `status` | `"open"` (not started), `"in_progress"` or `"done"` |
| Blocked | `blocked_by` | `"blocked_by": "Waiting for the venue contract"`; `""` means not blocked |
| Deadline | `deadline` and `due` | `deadline` is the text people see, `due` is the date (YYYY-MM-DD) that decides "Overdue". Change both. |
| Department | `dept` | `Partnerships`, `Operations`, `Marketing` or `Funding` |
| News | `news` | add a line at the top of the list: `{"date": "2026-12-20", "text": "..."}` |

Host, speakers, time and place for each workshop are at the top of that workshop's block. Status words there are `confirmed`, `potential` and `open`.

## Brand: fonts, colours and logos

The Brand page and the brand section that everyone's Claude reads both come from `"brand"` in `data.json`. It starts empty and shows "Coming soon".

1. Upload the logo files (SVG and PNG) to the `brand` folder in this repository. Only add font files you are allowed to share publicly; otherwise link to where people get them.
2. Fill in `"brand"`:

```json
"brand": {
  "contact": "Sieun Lee (Head of Marketing)",
  "intro": "One line on the look and feel.",
  "colours": [
    {"name": "Primary blue", "hex": "#000000", "use": "Backgrounds and headlines"}
  ],
  "fonts": [
    {"name": "Font name Bold", "use": "Headlines", "link": "https://fonts.google.com/..."},
    {"name": "Font name Regular", "use": "Body text", "file": "FontName-Regular.ttf"}
  ],
  "logos": [
    {"name": "Logo, dark", "file": "cbs-ai-logo-dark.svg", "on": "light", "use": "On white or light backgrounds"},
    {"name": "Logo, white", "file": "cbs-ai-logo-white.svg", "on": "dark", "use": "On dark backgrounds"}
  ],
  "rules": ["Keep clear space around the logo", "Never stretch or recolour the logo"]
}
```

Colours need a six-digit hex code. `file` names must match the files in the `brand` folder exactly. `on` is `light` or `dark`: the background the logo is made for.

## If something goes wrong

- Keep every quote mark and comma. A missing one stops the update; the dashboard then keeps showing the last working version, so nothing breaks for the team.
- A red cross on the Actions tab means the last change did not go through. Open `data.json`, fix the typo and commit again. Occasionally the publish step fails for no reason: press "Re-run jobs".
- The page is public. Don't add phone numbers, private emails, budgets or deal terms.

## Shared goals

A task everyone works toward (for example "Sign a case owner") gets `"shared": true` and an empty `responsible` list. It then shows "Everyone" as owner and is not counted as missing an owner.

## Partners, hosts and speakers

Only name a company or person on the dashboard once they are confirmed. Leads that are potential, contacted or in negotiation stay off the page; write "Not confirmed yet" instead.

## Things that disappear by themselves

The day after its date has passed, a workshop leaves the menu and the overview (it moves to "Already held" on How it works). A key fact with `{"text": "...", "until": "2026-12-28"}` and a task with `"expires": true` and a `due` date disappear the same way. Ordinary tasks never disappear: they turn Overdue instead.

## Documents (the brochure)

Files people can download live in the `docs/` folder and are listed under `documents` in `data.json`.
To release a new edition of the partnership brochure: replace `docs/CBS_AI_Academy_AI_Day_2027.pdf` with the new PDF (same file name, so the link stays the same) and change `edition` to the new date. Everyone's Claude project then gives out the new edition.

## Partners and day details (Academy Builder board)

Partners are tracked on the Academy Builder board, not in this repository. `board.json` is a copy of what the board says: only partners in the Secured stage, plus the time, place, lead and notes set for each day. It is written by the sync from the board; do not edit it by hand, because the next sync overwrites it. Partners at earlier stages are never copied to the site.
