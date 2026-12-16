# Academy 2027 organizer dashboard

Internal dashboard for the CBS AI Academy 2027 and AI Day organizers. A green menu on the left lists the workshops and AI Day. The overview greets each person by name and shows their own tasks, a countdown to the next event, open tasks to take and what needs attention. Every task has its own page.

Everything comes from one file, `data.json`. Edit that file and the site rebuilds itself.

## What's in here

| File | What it is |
|---|---|
| `data.json` | All content: workshops, AI Day, tasks, team, "What's new". The only file you normally edit. |
| `build.py` | Turns `data.json` into the site. |
| `style.css` | The look. |
| `.github/workflows/deploy.yml` | Rebuilds and publishes the site on every edit, and every 15 minutes to pick up new sign-ups. |
| `site/` | The built site. It's rebuilt automatically, so don't edit it by hand. |

The built site contains `index.html` (the list), `events/<id>.html` (one page per workshop with its tasks), `tasks/<id>.html` (one page per task), `info.html` (what's new, team, sign-up help, Claude setup) and `claude.txt` (everything as plain text, which the organizers' Claude projects read).

## One-time setup: GitHub (10 minutes)

1. Create a new **public** repository on GitHub called `academy-AI-DAY-2027`.
2. Upload every file and folder in this zip. Include the hidden `.github` folder. On a Mac, press Cmd+Shift+. in Finder to see it.
3. In the repository, go to Settings → Pages. Under "Build and deployment", set Source to **GitHub Actions**.
4. Go to the Actions tab and wait for the green tick. The board is live at `https://<your-username>.github.io/academy-AI-DAY-2027/`.
5. If your username isn't `lucfbuch`, change `site_url` at the top of `data.json`.

## One-time setup: sign-ups (15 minutes)

A GitHub page can't save clicks by itself. Pressing "Take it" therefore opens a Google Form with the task already filled in. The person adds their name and sends it, and the dashboard shows the name within about 15 minutes. The first person to sign up for a task becomes its owner; anyone after that is listed as a helper.

1. Create a Google Form with two short-answer questions, named exactly **Your name** and **Task**.
2. Under Responses, link the form to a new Google Sheet.
3. In the Sheet, go to File → Share → Publish to web. Pick the responses tab and **Comma-separated values (.csv)**, then publish. Copy the link.
4. In the Form, open the menu (⋮) → Get pre-filled link. Type `x` in Task, click "Get link" and copy it. The link contains something like `entry.123456789=x`.
5. Fill in `signup` in `data.json`:
   ```json
   "signup": {
     "form_url": "https://docs.google.com/forms/d/e/XXXX/viewform",
     "task_field": "entry.123456789",
     "csv_url": "https://docs.google.com/spreadsheets/d/e/XXXX/pub?gid=0&single=true&output=csv"
   }
   ```
   `form_url` is the pre-filled link up to and including `viewform`.
6. Commit. From then on, sign-ups appear on the board by themselves.

To take someone off a task, delete their row in the Sheet. If you typed their name into `data.json`, remove it there too.

## Everyday editing

Open `data.json` on GitHub, click the pencil, edit and commit. The site updates in about a minute.

- **New task:** copy an existing task block inside the right workshop and give it a new unique `id`.
- **Mark a task done:** set `"status": "done"`.
- **Put someone on a task directly:** `"responsible": ["Name"]`. One owner per task; add others under `"helpers"`.
- **Mark a task blocked:** write what it waits for in `"blocked_by"`. Empty text means not blocked.
- **Mark a blocker:** `"blocker": true` for tasks other tasks depend on.
- **Deadline:** `deadline` is the text people see; `due` (YYYY-MM-DD) is what decides when a task shows as overdue. Change both.
- **Time needed:** `effort`, free text.
- **Department:** `dept` decides which heading the task sits under on its workshop page: Partnerships, Operations, Marketing or Funding.
- **Always** change `updated` at the top and add a line to `news`, so people and their Claude can see what moved.
- Status words for hosts and speakers: `confirmed`, `potential`, `open`.

If GitHub shows a red cross under Actions after an edit, `data.json` has a typo, usually a missing comma or quote. Fix it and commit again.

Note: GitHub pauses the 15-minute schedule in repositories with no commits for 60 days. Regular edits keep it running. If sign-ups stop appearing, open Actions and press "Run workflow".
