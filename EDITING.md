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

## If something goes wrong

- Keep every quote mark and comma. A missing one stops the update; the dashboard then keeps showing the last working version, so nothing breaks for the team.
- A red cross on the Actions tab means the last change did not go through. Open `data.json`, fix the typo and commit again. Occasionally the publish step fails for no reason: press "Re-run jobs".
- The page is public. Don't add phone numbers, private emails, budgets or deal terms.
