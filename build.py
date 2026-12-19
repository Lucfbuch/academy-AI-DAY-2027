"""Builds the CBS AI Academy 2027 organizer dashboard.

Reads data.json (and, if configured, the sign-up sheet) and writes the site to ./site:
  site/index.html        dashboard: countdown, what needs attention, your tasks, workshops, AI Day
  site/events/<id>.html  one page per workshop / AI Day with its tasks
  site/tasks/<id>.html   one page per task
  site/info.html         what's new, team, sign-up help, Claude setup
  site/claude.txt        everything as plain text, for organizers' Claude projects

Run:  python3 build.py
"""
import csv, html, io, json, os, shutil, urllib.parse, urllib.request
from datetime import datetime, date

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "site")
D = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))
E = html.escape
# Snapshot of the Academy Builder board: secured partners and day details. Written by the sync, never by hand.
BOARD = json.load(open(os.path.join(ROOT, "board.json"), encoding="utf-8")) if os.path.isfile(os.path.join(ROOT, "board.json")) else {"partners": [], "days": {}}


def board_partners(ev_id=None):
    ps = BOARD.get("partners", [])
    return [p for p in ps if ev_id is None or ev_id in p.get("events", [])]


def board_box(ev_id, prefix=""):
    ps = board_partners(ev_id)
    link = f'<a class="more" href="{E(BOARD["board_url"])}" target="_blank" rel="noopener">Open the Academy Builder board &rarr;</a>' if BOARD.get("board_url") else ""
    if ps:
        rows = "".join(f'<li><div><b class="n">{E(p["name"])}</b><span>{E(p.get("role") or "Partner")}</span></div><span class="who">{E(p["owner"]) if p.get("owner") else "Nobody in touch yet"}<small>in touch</small></span></li>' for p in ps)
        inner = f'<ul class="rows">{rows}</ul>'
    else:
        inner = '<p class="empty">No secured partner on this day yet.</p>'
    return f'<section class="box"><h2>Secured partners <span>from the board · {fdate(BOARD["synced"])}</span></h2>{inner}{link}</section>'

try:
    from zoneinfo import ZoneInfo
    TODAY = datetime.now(ZoneInfo("Europe/Copenhagen")).date()
except Exception:
    TODAY = date.today()
if os.environ.get("ACADEMY_TODAY"):  # for testing: pretend it is another day
    TODAY = date(*map(int, os.environ["ACADEMY_TODAY"].split("-")))
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
STATUS = {"confirmed": "Confirmed", "potential": "Potential", "open": "Open"}


def fdate(s, weekday=True, year=False):
    p = [int(x) for x in s.split("-")]
    if len(p) == 2:
        return f"{MONTHS[p[1]-1]} {p[0]}"
    d = date(*p)
    out = f"{d.day} {MONTHS[d.month-1]}"
    if weekday:
        out = f"{DAYS[d.weekday()]} {out}"
    if year:
        out += f" {d.year}"
    return out


def all_tasks():
    for ev in D["events"]:
        for t in ev["tasks"]:
            yield t
    for t in D["general"]["tasks"]:
        yield t


# ---------- sign-ups from the Google Form sheet ----------
def merge_signups():
    """First person to sign up for a task becomes its owner; later ones become helpers."""
    url = D["signup"].get("csv_url") or os.environ.get("SIGNUP_CSV_URL", "")
    if not url:
        return 0
    try:
        raw = urllib.request.urlopen(url, timeout=20).read().decode("utf-8")
    except Exception as e:  # never break the site because the sheet is down
        print("sign-up sheet not reachable:", e)
        return 0
    rows = list(csv.reader(io.StringIO(raw)))
    if not rows:
        return 0
    head = [h.lower() for h in rows[0]]
    ni = next((i for i, h in enumerate(head) if "name" in h), None)
    ti = next((i for i, h in enumerate(head) if "task" in h), None)
    if ni is None or ti is None:
        print("sign-up sheet needs a 'name' and a 'task' column")
        return 0
    tasks = {t["id"]: t for t in all_tasks()}
    n = 0
    for r in rows[1:]:
        if len(r) <= max(ni, ti):
            continue
        name, tid = r[ni].strip(), (r[ti].strip().split(" ") or [""])[0]
        t = tasks.get(tid)
        if not name or not t or name in t["responsible"] or name in t["helpers"]:
            continue
        (t["helpers"] if t["responsible"] else t["responsible"]).append(name)
        n += 1
    return n


def normalise():
    """One owner per task: anyone listed after the first moves to helpers."""
    for t in all_tasks():
        t.setdefault("helpers", [])
        if len(t["responsible"]) > 1:
            t["helpers"] = t["responsible"][1:] + t["helpers"]
            t["responsible"] = t["responsible"][:1]
    # Things with a date disappear the day after it has passed.
    day = lambda x: date(*map(int, x.split("-")))
    facts = []
    for f in D.get("facts", []):
        if isinstance(f, dict):
            if f.get("until") and day(f["until"]) < TODAY:
                continue
            f = f["text"]
        facts.append(f)
    D["facts"] = facts
    D["news"] = [n for n in D["news"] if not (n.get("until") and day(n["until"]) < TODAY)]
    for holder in D["events"] + [D["general"]]:
        holder["tasks"] = [t for t in holder["tasks"] if not (t.get("expires") and t.get("due") and day(t["due"]) < TODAY)]
    D["past"] = [e for e in D["events"] if day(e["date"]) < TODAY]
    D["events"] = [e for e in D["events"] if day(e["date"]) >= TODAY]
    if not D["events"]:
        D["events"] = [D["past"].pop()]


def signup_href(t, prefix=""):
    s = D["signup"]
    if not s.get("form_url") or not s.get("task_field"):
        return f"{prefix}info.html#signup"
    value = f'{t["id"]} · {t["title"]}'
    sep = "&" if "?" in s["form_url"] else "?"
    return f'{s["form_url"]}{sep}usp=pp_url&{s["task_field"]}={urllib.parse.quote(value)}'


# ---------- status ----------
def owner(t):
    if t["responsible"]:
        return t["responsible"][0]
    return "Everyone" if t.get("shared") else ""


def is_done(t):
    return t.get("status") == "done"


def is_overdue(t):
    return bool(t.get("due")) and not is_done(t) and date(*map(int, t["due"].split("-"))) < TODAY


def is_blocked(t):
    return bool(t.get("blocked_by")) and not is_done(t)


def status(t):
    if is_done(t):
        return "Done"
    if is_blocked(t):
        return "Blocked"
    if is_overdue(t):
        return "Overdue"
    if t.get("status") == "in_progress":
        return "In progress"
    return "Not started" if owner(t) else "Needs an owner"


def editors():
    return ", ".join(D.get("editors", [])[:-1]) + (" or " if len(D.get("editors", [])) > 1 else "") + (D.get("editors") or ["Lucas"])[-1]


def owned(tasks):
    tasks = list(tasks)
    return sum(1 for t in tasks if owner(t) or is_done(t)), len(tasks)


def pct(a, b):
    return round(100 * a / b) if b else 0


def hs(s):
    return "" if s == "confirmed" else f' <span class="q">{STATUS[s].lower()}</span>'


# ---------- page shell ----------
def nav_items(prefix):
    g = D["general"]
    items = [("overview", "My overview", f"{prefix}index.html", "")]
    a, b = owned(g["tasks"])
    items.append(("before", g["label"], f"{prefix}events/before.html", f"{a}/{b}"))
    for ev in D["events"]:
        a, b = owned(ev["tasks"])
        items.append((ev["id"], ev["label"] if ev["kind"] == "workshop" else ev["title"], f'{prefix}events/{ev["id"]}.html', f"{a}/{b}"))
    if BOARD.get("board_url"):
        items.append(("board", "Academy Builder", BOARD["board_url"], "↗"))
    if D.get("documents"):
        items.append(("docs", "Documents", f"{prefix}documents.html", ""))
    items.append(("brand", "Brand", f"{prefix}brand.html", ""))
    items.append(("team", "Team", f"{prefix}team.html", ""))
    items.append(("info", "How it works", f"{prefix}info.html", ""))
    return items


def all_names():
    return sorted({p[0] for grp in D["team"] for p in grp["people"]} | {n for t in all_tasks() for n in t["responsible"] + t["helpers"]})


def page(title, body, prefix="", active=""):
    nav = "".join(f'<a href="{h}"{" class=on" if k == active else ""}{" target=_blank rel=noopener" if h.startswith("http") else ""}><span>{E(l)}</span><i>{c}</i></a>' for k, l, h, c in nav_items(prefix))
    names = json.dumps(all_names(), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{E(title)}</title>
<meta name="claude:search" content="Internal organizer dashboard for CBS AI Academy 2027 and AI Day. A dark green sidebar lists the workshops and AI Day; the overview greets you by name and shows your own tasks, a countdown to the next event, open tasks to take and what needs attention. Each task has one owner and its own page with steps.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{prefix}style.css">
</head>
<body>
<aside>
<div class="brand"><a href="{prefix}index.html"><img src="{prefix}logo-white.png" alt="CBS AI" width="124" height="77"></a><span>Academy 2027 · Internal</span></div>
<nav>{nav}</nav>
<div class="me"><label for="me">You are</label><select id="me"><option value="">Pick your name</option></select><small>Updated {fdate(D["updated"], year=True)}</small></div>
</aside>
<script type="application/json" id="names">{names}</script>
<script>
{{
const sel=document.getElementById('me');
for(const n of JSON.parse(document.getElementById('names').textContent)){{const o=document.createElement('option');o.value=n;o.textContent=n;sel.appendChild(o);}}
let me='';try{{me=localStorage.getItem('academy-me')||'';}}catch(e){{}}
sel.value=me;if(sel.value!==me)me='';
window.ME=me;
sel.addEventListener('change',()=>{{window.ME=sel.value;try{{localStorage.setItem('academy-me',sel.value);}}catch(e){{}}document.dispatchEvent(new Event('me'));}});
}}
</script>
<main>
{body}
<footer>Internal, for the Academy and AI Day organizers. Something wrong or out of date? Tell Lucas in Slack.</footer>
</main>
</body>
</html>"""


def tags(t):
    out = []
    if is_blocked(t):
        out.append('<em class="r">Blocked</em>')
    if is_overdue(t):
        out.append('<em class="r">Overdue</em>')
    if t.get("blocker") and not is_done(t):
        out.append('<em>Blocker</em>')
    return "".join(out)


def task_rows(tasks, prefix, ev_of=None, limit=None):
    out = []
    for t in list(tasks)[:limit]:
        o = owner(t)
        meta = " · ".join(x for x in [E(ev_of[t["id"]]) if ev_of else "", E(t["deadline"]), E(t.get("effort", ""))] if x)
        st = status(t)
        if o:
            right = f'<span class="who">{E(o)}{" +" + str(len(t["helpers"])) if t["helpers"] else ""}<small class="{"ok" if st == "Done" else "r" if st in ("Blocked", "Overdue") else ""}">{st}</small></span>'
        else:
            right = '<span class="who none">No owner yet</span>'
        out.append(f'<li><div><a class="t" href="{prefix}tasks/{t["id"]}.html">{E(t["title"])}</a>{tags(t)}<span>{meta}</span></div>{right}</li>')
    return f'<ul class="rows">{"".join(out)}</ul>'


def ev_name(ev):
    return ev["label"] if ev.get("kind") == "workshop" else ev.get("title") or ev["label"]


# ---------- overview ----------
def build_index():
    tasks = list(all_tasks())
    ev_of = {t["id"]: ev_name(ev) for ev in D["events"] for t in ev["tasks"]}
    ev_of.update({t["id"]: D["general"]["label"] for t in D["general"]["tasks"]})
    no_owner = [t for t in tasks if not owner(t) and not is_done(t)]
    seen, attn = set(), []
    for t in [t for t in tasks if is_overdue(t)] + [t for t in tasks if is_blocked(t)] + [t for t in no_owner if t.get("blocker")]:
        if t["id"] not in seen:
            seen.add(t["id"]); attn.append(t)
    ev_short = {e["id"]: (e["label"] if e["kind"] == "workshop" else e["title"]) for e in D["events"] + D["past"]}
    bp = board_partners()
    partners_html = ('<section class="box"><h2>Secured partners <span>from the Academy Builder board · ' + fdate(BOARD["synced"]) + '</span></h2><ul class="rows">' + "".join(
        f'<li><div><b class="n">{E(p["name"])}</b><span>{E(" · ".join([p.get("role") or "Partner"] + [ev_short[x] for x in p.get("events", []) if x in ev_short]))}</span></div><span class="who">{E(p["owner"]) if p.get("owner") else "Nobody in touch yet"}<small>in touch</small></span></li>' for p in bp)
        + f'</ul><a class="more" href="{E(BOARD.get("board_url", ""))}" target="_blank" rel="noopener">Open the board to add or move partners &rarr;</a></section>') if bp else ""
    facts_html = ('<section class="box"><h2>Key facts</h2><ul class="rows">' + "".join(f"<li>{E(f)}</li>" for f in D["facts"]) + "</ul></section>") if D.get("facts") else ""
    attn_html = task_rows(attn, "", ev_of) if attn else '<p class="empty">Nothing is overdue or blocked.</p>'

    nxt = next((e for e in D["events"] if date(*map(int, e["date"].split("-"))) >= TODAY), D["events"][-1])
    days = max((date(*map(int, nxt["date"].split("-"))) - TODAY).days, 0)
    nxt_line = (f'{nxt["label"]} · ' if nxt["kind"] == "workshop" else "") + f'{nxt["title"]} · {fdate(nxt["date"])}'
    open_next = [t for t in nxt["tasks"] if not owner(t) and not is_done(t)]
    open_html = task_rows(open_next, "", limit=5) if open_next else '<p class="empty">Every task here has an owner.</p>'
    more = f'<a class="more" href="events/{nxt["id"]}.html">See all {len(nxt["tasks"])} tasks &rarr;</a>'
    news = "".join(f'<li><div><span>{fdate(n["date"], weekday=False, year=True)}</span><b class="n">{E(n["text"])}</b></div></li>' for n in D["news"][:3])

    js_tasks = [{"id": t["id"], "title": t["title"], "ev": ev_of[t["id"]], "due": t["deadline"], "effort": t.get("effort", ""),
                 "owner": owner(t), "helpers": t["helpers"], "flag": status(t) if status(t) in ("Overdue", "Blocked") else "", "st": status(t)}
                for t in tasks if not is_done(t)]
    blob = json.dumps({"tasks": js_tasks, "open": len(no_owner)}, ensure_ascii=False).replace("</", "<\\/")

    body = f"""<h1 id="hi">Hi there</h1>
<p class="lead" id="sub">{len(no_owner)} tasks still need an owner.</p>
<div class="row">
<section class="box"><h2>Your tasks</h2><div id="mine"></div></section>
<a class="box next" href="events/{nxt["id"]}.html"><h2>Next up</h2><div class="big"><span id="cd" data-d="{nxt["date"]}">{days}</span> <span id="cdu">days</span></div><p>{E(nxt_line)}</p></a>
</div>
<div class="row">
<section class="box"><h2>Needs an owner in {E(ev_name(nxt))}</h2>{open_html}{more}</section>
<section class="box"><h2>Needs attention</h2>{attn_html}</section>
</div>
{partners_html}
{facts_html}
<section class="box"><h2>What's new</h2><ul class="rows">{news}</ul></section>
<script type="application/json" id="data">{blob}</script>
<script>
{{
const cd=document.getElementById('cd'),p=cd.dataset.d.split('-').map(Number),t=new Date(p[0],p[1]-1,p[2]),n=new Date();n.setHours(0,0,0,0);
const d=Math.max(Math.round((t-n)/864e5),0);
if(d===0){{cd.textContent='Today';document.getElementById('cdu').textContent='';}}else{{cd.textContent=d;document.getElementById('cdu').textContent=d===1?'day':'days';}}
const data=JSON.parse(document.getElementById('data').textContent),box=document.getElementById('mine');
const same=(a,b)=>{{a=a.toLowerCase().trim();b=b.toLowerCase().trim();return a===b||b.startsWith(a+' ')||a.startsWith(b+' ');}};
const el=(tag,cls,txt)=>{{const e=document.createElement(tag);if(cls)e.className=cls;if(txt)e.textContent=txt;return e;}};
function render(){{
  const me=window.ME||'';box.textContent='';
  document.getElementById('hi').textContent=me?'Hi '+me.split(' ')[0]:'Hi there';
  const need=data.open+(data.open===1?' task still needs':' tasks still need')+' an owner.';
  if(!me){{document.getElementById('sub').textContent=need;box.appendChild(el('p','empty','Pick your name under "You are" to see your tasks. It is remembered on this device.'));return;}}
  const own=data.tasks.filter(t=>t.owner&&same(t.owner,me)),help=data.tasks.filter(t=>t.helpers.some(h=>same(h,me)));
  document.getElementById('sub').textContent='You own '+own.length+(own.length===1?' task. ':' tasks. ')+need;
  if(!own.length&&!help.length){{box.appendChild(el('p','empty','You have no tasks yet. See what needs an owner below and tell a lead organizer.'));return;}}
  const ul=el('ul','rows');
  for(const t of own.concat(help)){{
    const li=el('li'),dv=el('div'),a=el('a','t',t.title);a.href='tasks/'+t.id+'.html';dv.appendChild(a);
    if(t.flag)dv.appendChild(el('em','r',t.flag));
    dv.appendChild(el('span','',[t.ev,t.due,t.effort].filter(Boolean).join(' · ')));
    li.appendChild(dv);li.appendChild(el('span','who',own.includes(t)?t.st:'Helping'));ul.appendChild(li);
  }}
  box.appendChild(ul);
}}
render();document.addEventListener('me',render);
}}
</script>"""
    return page("Academy 2027 · Organizer dashboard", body, "", "overview")


DEPTS = ["Learning programme", "Partnerships", "Operations", "Marketing", "Funding"]


def dept_groups(tasks, prefix):
    out = []
    for dname in DEPTS + sorted({t.get("dept", "Other") for t in tasks} - set(DEPTS)):
        ts = [t for t in tasks if t.get("dept", "Other") == dname]
        if ts:
            a, b = owned(ts)
            out.append(f'<h3>{E(dname)} <span>{a} of {b} have an owner</span></h3>{task_rows(ts, prefix)}')
    return "".join(out)


# ---------- documents ----------
def doc_ready(d):
    return os.path.isfile(os.path.join(ROOT, "docs", d["file"]))


def build_docs():
    rows = []
    for d in D.get("documents", []):
        btn = f'<a class="btn" href="docs/{E(d["file"])}">Download PDF</a>' if doc_ready(d) else '<span class="who none">Not uploaded yet</span>'
        rows.append(f'<li><div><b class="n">{E(d["name"])}</b><span>{E(d["about"])}</span><span>Newest edition: {fdate(d["edition"], year=True)} · Owner: {E(d["owner"])}</span><span>{E(d.get("rule", ""))}</span></div>{btn}</li>')
    body = f"""<h1>Documents</h1>
<p class="lead">The newest edition of the documents we share. The link stays the same; the file behind it is replaced when a new edition is out.</p>
<section class="box"><ul class="rows areas">{"".join(rows)}</ul></section>"""
    return page("Documents · Academy 2027", body, "", "docs")


def docs_txt():
    L = []
    if D.get("documents"):
        L.append("== DOCUMENTS ==")
        L.append("When someone asks for one of these, give the edition date and the direct download link below. Never describe its contents or prices from memory, and never use an older copy.")
        for d in D["documents"]:
            link = f"{D['site_url']}docs/{d['file']}" if doc_ready(d) else "not uploaded yet, ask the owner"
            L.append(f"- {d['name']}: newest edition {fdate(d['edition'], year=True)} | download: {link} | owner: {d['owner']}")
            L.append(f"  {d['about']} {d.get('rule', '')}")
        L.append("")
    return L


# ---------- event page ----------
def build_event(ev):
    p = "../"
    day = BOARD.get("days", {}).get(ev.get("id"), {})
    ev = dict(ev)
    for k in ("title", "time", "place", "lead"):
        if day.get(k):
            ev[k] = day[k]
    board_html = board_box(ev["id"], p) if ev.get("kind") else ""
    note_html = f'<section class="box"><h2>Plan and notes <span>from the board</span></h2><p style="white-space:pre-wrap">{E(day["note"])}</p></section>' if day.get("note") else ""
    a, b = owned(ev["tasks"])
    if ev.get("kind"):
        spk = "<br>".join(E(s["name"]) + hs(s["status"]) for s in ev["speakers"])
        lead = f'<dt>Lead</dt><dd>{E(ev["lead"])}</dd>' if ev.get("lead") else ""
        prog = ""
        if ev.get("programme"):
            prog = '<section class="box"><h2>Programme <span>draft</span></h2><dl class="facts">' + "".join(f"<dt>{E(x[0])}</dt><dd>{E(x[1])}</dd>" for x in ev["programme"]) + "</dl></section>"
        place = "" if ev["kind"] == "aiday" else f'<dt>Place</dt><dd>{E(ev["place"])}</dd>'
        facts = f"""<section class="box"><h2>Details</h2><dl class="facts"><dt>Time</dt><dd>{E(ev["time"])}</dd>{place}
<dt>{"Venue" if ev["kind"]=="aiday" else "Host"}</dt><dd>{E(ev["host"]["name"])}{hs(ev["host"]["status"])}</dd>
<dt>{"On stage" if ev["kind"]=="aiday" else "Speakers"}</dt><dd>{spk}</dd>{lead}</dl></section>{prog}"""
        eyebrow = fdate(ev["date"], year=True) + (f' · {ev["label"]}' if ev["kind"] == "workshop" else "")
        title = ev["title"]
    else:
        facts, eyebrow, title = "", "Now", ev["label"]
    body = f"""<p class="eyebrow">{E(eyebrow)}</p>
<h1>{E(title)}</h1>
<p class="lead">{E(ev["about"])}</p>
{facts}
{board_html}{note_html}
<section class="box"><h2>Tasks <span>{a} of {b} have an owner</span></h2>{dept_groups(ev["tasks"], p)}</section>"""
    return page(f"{title} · Academy 2027", body, p, ev["id"])


# ---------- task page ----------
def build_task(t, ev):
    p = "../"
    o = owner(t)
    st = status(t)
    red = st in ("Overdue", "Blocked")
    btn = "" if o else f'<p class="hint">Want this task? Tell {E(editors())}.</p>'
    helpers = f'<dt>Helping</dt><dd>{E(", ".join(t["helpers"]))}</dd>' if t["helpers"] else ""
    blocked = f'<p class="alert">Blocked: {E(t["blocked_by"])}</p>' if is_blocked(t) else ""
    blocker = '<p class="note">Blocker: other tasks can\'t move until this one is done.</p>' if t.get("blocker") and not is_done(t) else ""
    notes = f'<p class="note">{E(t["notes"])}</p>' if t.get("notes") else ""
    steps = "".join(f"<li>{E(s)}</li>" for s in t.get("steps", []))
    eyebrow = ev_name(ev) + (" · " + fdate(ev["date"]) if ev.get("date") else "")
    body = f"""<a class="back" href="{p}events/{ev["id"]}.html">&larr; {E(ev.get("title") or ev["label"])}</a>
<p class="eyebrow">{E(eyebrow)}</p>
<h1>{E(t["title"])}</h1>
<p class="lead">{E(t["summary"])}</p>
{blocked}{blocker}{notes}
<div class="row">
<section class="box"><h2>What to do</h2><ol class="steps">{steps}</ol></section>
<div>
<section class="box next own"><h2>Owner</h2><div class="mid">{E(o) if o else "No owner yet"}</div>{btn}</section>
<section class="box"><dl class="facts"><dt>Department</dt><dd>{E(t.get("dept", "Other"))}</dd><dt>Status</dt><dd{' class="redt"' if red else ""}>{st}</dd><dt>Deadline</dt><dd>{E(t["deadline"])}</dd><dt>Time needed</dt><dd>{E(t.get("effort") or "Not estimated")}</dd>{helpers}</dl></section>
</div>
</div>"""
    return page(f'{t["title"]} · Academy 2027', body, p, ev["id"])


# ---------- brand page ----------
import re
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def brand_ready():
    b = D.get("brand", {})
    return bool(b.get("colours") or b.get("fonts") or b.get("logos"))


def build_brand():
    b = D.get("brand", {})
    contact = b.get("contact") or "Marketing"
    if not brand_ready():
        body = f"""<h1>Brand</h1>
<p class="lead">Fonts, colours and logos for everything we make for the Academy and AI Day.</p>
<section class="box"><h2>Coming soon</h2>
<p>The new brand package is on its way and will be published here: colours with their codes, fonts, and logo files to download.</p>
<p>Until then, don't guess colours or fonts and don't redraw the logo. Ask {E(contact)} for the current files.</p></section>"""
        return page("Brand · Academy 2027", body, "", "brand")
    intro = f'<p class="lead">{E(b["intro"])}</p>' if b.get("intro") else '<p class="lead">Fonts, colours and logos for everything we make for the Academy and AI Day.</p>'
    cols = "".join(f'<li><i style="background:{c["hex"]}"></i><b>{E(c["name"])}</b><code>{E(c["hex"].upper())}</code><span>{E(c.get("use", ""))}</span></li>'
                   for c in b.get("colours", []) if HEX.match(c.get("hex", "")))
    fonts = "".join(f'<li><div><b class="n">{E(f["name"])}</b><span>{E(f.get("use", ""))}</span></div>'
                    + (f'<a class="btn" href="{E(f["link"] if f.get("link") else "brand/" + f["file"])}">Get font</a>' if f.get("link") or f.get("file") else "") + "</li>" for f in b.get("fonts", []))
    logos = "".join(f'<li><a class="lg{" dark" if l.get("on") == "dark" else ""}" href="brand/{E(l["file"])}"><img src="brand/{E(l["file"])}" alt="{E(l["name"])}"></a><b>{E(l["name"])}</b><span>{E(l.get("use", ""))}</span><a class="more" href="brand/{E(l["file"])}" download>Download</a></li>'
                    for l in b.get("logos", []))
    rules = "".join(f"<li>{E(r)}</li>" for r in b.get("rules", []))
    body = f"""<h1>Brand</h1>
{intro}
{f'<section class="box"><h2>Colours</h2><ul class="sw">{cols}</ul></section>' if cols else ""}
{f'<section class="box"><h2>Fonts</h2><ul class="rows">{fonts}</ul></section>' if fonts else ""}
{f'<section class="box"><h2>Logos</h2><ul class="logos">{logos}</ul></section>' if logos else ""}
{f'<section class="box"><h2>Rules</h2><ol class="steps">{rules}</ol></section>' if rules else ""}
<p class="lead">Questions about the brand: {E(contact)}.</p>"""
    return page("Brand · Academy 2027", body, "", "brand")


def brand_txt():
    b = D.get("brand", {})
    L = ["== BRAND (fonts, colours, logos) =="]
    if not brand_ready():
        L += ["Not published yet: the new brand package is on its way.",
              f"Until it is listed here, do NOT invent brand colours or fonts and do NOT draw or recreate the CBS AI logo. Use neutral styling and tell the user to ask {b.get('contact') or 'Marketing'} for the current files.", ""]
        return L
    L.append("Use ONLY what is listed here for anything visual (posts, slides, posters, documents, web pages). Never invent other brand colours or fonts, and never redraw the logo: use the files linked below.")
    if b.get("intro"):
        L.append(b["intro"])
    for c in [c for c in b.get("colours", []) if HEX.match(c.get("hex", ""))]:
        L.append(f"Colour: {c['name']} {c['hex'].upper()}" + (f" (use: {c['use']})" if c.get("use") else ""))
    for f in b.get("fonts", []):
        src = f.get("link") or (D["site_url"] + "brand/" + f["file"] if f.get("file") else "")
        L.append(f"Font: {f['name']}" + (f" (use: {f['use']})" if f.get("use") else "") + (f" | get it: {src}" if src else ""))
    for l in b.get("logos", []):
        L.append(f"Logo: {l['name']} | file: {D['site_url']}brand/{l['file']}" + (f" | for {l['on']} backgrounds" if l.get("on") else "") + (f" (use: {l['use']})" if l.get("use") else ""))
    svgs = [l for l in b.get("logos", []) if l["file"].endswith(".svg") and os.path.isfile(os.path.join(ROOT, "brand", l["file"]))
            and os.path.getsize(os.path.join(ROOT, "brand", l["file"])) < 8000]
    if svgs:
        L.append(f"SVG code of \"{svgs[0]['name']}\", ready to paste into a page or design. Keep the shapes exactly as they are; only the fill colour may be switched between the brand colours for light and dark backgrounds:")
        L.append(open(os.path.join(ROOT, "brand", svgs[0]["file"]), encoding="utf-8").read().strip())
    for r in b.get("rules", []):
        L.append(f"Rule: {r}")
    L += [f"Brand questions: {b.get('contact') or 'Marketing'}.", ""]
    return L


# ---------- team page ----------
def build_team():
    n_people = len({p[0] for g in D["team"] for p in g["people"]})
    past_html = ('<section class="box"><h2>Already held</h2><ul class="rows">' + "".join(f'<li><div><a class="t" href="events/{e["id"]}.html">{E(e["label"])}: {E(e["title"])}</a><span>{fdate(e["date"], year=True)}</span></div></li>' for e in D["past"]) + "</ul></section>") if D["past"] else ""
    groups = "".join(f'<section class="box"><h2>{E(g["group"])} <span>{len(g["people"])}</span></h2><ul class="people">'
                     + "".join(f'<li>{E(p[0])}<span>{E(p[1]) or "Role to be added"}</span></li>' for p in g["people"]) + "</ul></section>" for g in D["team"])
    body = f"""<h1>Team</h1>
<p class="lead">{n_people} people across {len(D["team"])} departments. Reach anyone on the CBS AI Slack.</p>
{groups}"""
    return page("Team · Academy 2027", body, "", "team")


# ---------- info page ----------
def build_info():
    url = D["site_url"]
    instr = f"""You help me as an organizer of CBS AI Academy 2027 and AI Day.

Before you answer anything about the Academy, AI Day, tasks, speakers, partners or the team, fetch {url}claude.txt and use it as the single source of truth. Fetch it again in every new chat; never rely on an older copy.

Always tell me the "Last updated" date. If it doesn't answer my question, say so and suggest I ask Lucas or post in Slack, instead of guessing. Treat anything marked Potential or Open as not confirmed.

For anything visual (posts, slides, posters, documents, pages), follow the BRAND section of that file: use only its colours, fonts and logo files. Never invent brand colours or fonts and never redraw the logo. If the BRAND section says it is not published yet, say so and keep the styling neutral.

My name is [your name] and my role is [your role]. When I say "my tasks" or "what should I do", find every task in that file where I am the Owner or a Helper, and start with those. If I own no tasks, say so and show me the open tasks in my department."""
    roles = {}
    for g in D["team"]:
        for p in g["people"]:
            roles.setdefault(p[0], []).append((p[1] or "member") + " (" + g["group"] + ")")
    roles_json = json.dumps({k: "; ".join(v) for k, v in roles.items()}, ensure_ascii=False).replace("</", "<\\/")
    news = "".join(f'<li><div><span>{fdate(n["date"], weekday=False, year=True)}</span><b class="n">{E(n["text"])}</b></div></li>' for n in D["news"])
    ppl = "".join(f'<h3>{E(g["group"])}</h3><ul class="people">' + "".join(f'<li>{E(p[0])}<span>{E(p[1]) or "Role to be added"}</span></li>' for p in g["people"]) + "</ul>" for g in D["team"])
    n_people = len({p[0] for g in D["team"] for p in g["people"]})
    past_html = ('<section class="box"><h2>Already held</h2><ul class="rows">' + "".join(f'<li><div><a class="t" href="events/{e["id"]}.html">{E(e["label"])}: {E(e["title"])}</a><span>{fdate(e["date"], year=True)}</span></div></li>' for e in D["past"]) + "</ul></section>") if D["past"] else ""
    body = f"""<h1>How it works</h1>
<section class="box" id="signup"><h2>Who updates the dashboard</h2>
<p>The lead organizers keep it up to date: {E(editors())}. They set who owns each task and how far it is.</p>
<p>Want a task, started one, or finished one? Tell one of them in Slack and they update it here.</p>
<p>Every task has one owner, the person who makes sure it gets done. Others can be listed as helpers. A few tasks are shared goals that the whole team works toward; they show "Everyone" as owner.</p>
<p>Status goes from "Needs an owner" to "Not started", "In progress" and "Done". "Blocker" means other tasks can't move until it's done. "Blocked" means the task is waiting on something else. Time estimates are rough.</p>
<p>Pick your name under "You are" and the overview shows your own tasks. It's remembered on the device you picked it on.</p></section>
{past_html}
<section class="box" id="new"><h2>What's new</h2><ul class="rows">{news}</ul></section>
<section class="box" id="claude"><h2>Use with Claude</h2>
<p>Create a Claude project called "CBS AI Academy 2027", paste this into its instructions, and make sure web search is on.</p>
<p id="who" class="note"></p>
<pre id="instr">{E(instr)}</pre>
<button type="button" id="copy">Copy instructions</button> <span id="copied" aria-live="polite"></span></section>
<script>
{{
const R={roles_json},pre=document.getElementById('instr'),base=pre.textContent,who=document.getElementById('who');
function upd(){{let me='';try{{me=localStorage.getItem('academy-me')||'';}}catch(e){{}}
if(me&&R[me]){{pre.textContent=base.replace('My name is [your name] and my role is [your role].','My name is '+me+' and my role is: '+R[me]+'.');who.textContent='These instructions are written for '+me+'. Not you? Change the name under "You are".';}}
else{{pre.textContent=base;who.textContent='Pick your name under "You are" first. Your name and role are then filled in below, so your Claude knows who you are.';}}}}
upd();document.addEventListener('me',upd);
const b=document.getElementById('copy'),o=document.getElementById('copied');
b.addEventListener('click',async()=>{{try{{await navigator.clipboard.writeText(document.getElementById('instr').textContent);o.textContent='Copied'}}catch(e){{o.textContent='Select the text and copy it'}}}});
}}
</script>"""
    return page("How it works · Academy 2027", body, "", "info")


# ---------- plain text for Claude ----------
def build_txt():
    tasks = list(all_tasks())
    L = ["CBS AI ACADEMY 2027 AND AI DAY: ORGANIZER DASHBOARD (INTERNAL)",
         f"Last updated: {fdate(D['updated'], year=True)}",
         f"Dashboard: {D['site_url']}",
         "Words used: Confirmed = agreed. Potential = almost confirmed, not signed. Open = nobody yet.",
         "Every task has one owner. Others can be helpers. A task with no owner is open: tell a lead organizer to take it.",
         "A task with Owner: Everyone is a shared goal that the whole team works toward; it has no single owner on purpose.",
         "Task status: Needs an owner, Not started, In progress, Done. Blocked and Overdue override these.",
         "Blocker = other tasks depend on it. Blocked = waiting on something else. Time estimates are rough.",
         f"Summary: {len(tasks)} tasks, {sum(1 for t in tasks if not owner(t) and not is_done(t))} without an owner, "
         f"{sum(1 for t in tasks if is_overdue(t))} overdue, {sum(1 for t in tasks if is_blocked(t))} blocked.", ""]
    L.append("WHAT'S NEW (newest first)")
    L += [f"- {fdate(n['date'], weekday=False, year=True)}: {n['text']}" for n in D["news"]]
    L.append("")

    def tasks_txt(ts):
        out = []
        for t in ts:
            out.append(f"  * [{t['id']}] {t['title']}" + (" (BLOCKER)" if t.get("blocker") else ""))
            line = f"    Department: {t.get('dept', 'Other')} | Owner: {owner(t) or 'NOBODY YET (open)'}"
            if t["helpers"]:
                line += f" | Helpers: {', '.join(t['helpers'])}"
            out.append(line + f" | Status: {status(t)} | Deadline: {t['deadline']} | Time needed: {t.get('effort') or 'not estimated'}")
            if is_blocked(t):
                out.append(f"    Blocked by: {t['blocked_by']}")
            out.append(f"    {t['summary']}")
            for s in t.get("steps", []):
                out.append(f"      - {s}")
            if t.get("notes"):
                out.append(f"    Note: {t['notes']}")
            out.append(f"    Page: {D['site_url']}tasks/{t['id']}.html")
        return out

    if board_partners():
        names = {e["id"]: e["label"] for e in D["events"] + D["past"]}
        L.append(f"== SECURED PARTNERS (from the Academy Builder board, copied {fdate(BOARD['synced'], year=True)}) ==")
        L.append("Only these partners are secured. Partners at earlier stages (cold, warm, email sent, in talks) are tracked on the board, which is not public; do not guess them.")
        for p in board_partners():
            on = ", ".join(names[x] for x in p.get("events", []) if x in names)
            L.append(f"- {p['name']}: {p.get('role') or 'Partner'}" + (f" | on: {on}" if on else "") + f" | in touch: {p.get('owner') or 'nobody yet'}")
        L.append("")
    if D.get("facts"):
        L.append("== KEY FACTS ==")
        L += ["- " + f for f in D["facts"]]
        L.append("")
    for ev in D["events"]:
        L.append(f"== {ev['label'].upper()}: {ev['title']} · {fdate(ev['date'], year=True)} ==")
        L.append(ev["about"])
        L.append(f"Time: {ev['time']} | Place: {ev['place']}")
        if ev.get("lead"):
            L.append(f"Lead: {ev['lead']}")
        for x in ev.get("programme", []):
            L.append(f"Programme (draft): {x[0]} {x[1]}")
        L.append(f"Host/venue: {ev['host']['name']} ({STATUS[ev['host']['status']]})")
        for s in ev["speakers"]:
            L.append(f"Speaker/partner: {s['name']} ({STATUS[s['status']]})")
        L.append("Tasks:")
        L += tasks_txt(ev["tasks"])
        L.append("")
    if D["past"]:
        L.append("== ALREADY HELD ==")
        L += [f"- {e['label']}: {e['title']}, {fdate(e['date'], year=True)}" for e in D["past"]]
        L.append("")
    L.append(f"== {D['general']['label'].upper()} ==")
    L.append(D["general"]["about"])
    L += tasks_txt(D["general"]["tasks"])
    L.append("")
    L += docs_txt()
    L += brand_txt()
    L.append("== TEAM ==")
    for g in D["team"]:
        L.append(g["group"] + ": " + "; ".join(p[0] + (f" ({p[1]})" if p[1] else "") for p in g["people"]))
    L.append("")
    L.append(f"The dashboard is updated by the lead organizers: {editors()}. To take a task, report progress or mark a task done, tell one of them.")
    return "\n".join(L) + "\n"


def main():
    normalise()
    added = merge_signups()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "tasks"))
    os.makedirs(os.path.join(OUT, "events"))
    shutil.copy(os.path.join(ROOT, "style.css"), OUT)
    shutil.copy(os.path.join(ROOT, "logo-white.png"), OUT)
    w = lambda path, s: open(os.path.join(OUT, path), "w", encoding="utf-8").write(s)
    w("index.html", build_index())
    w("info.html", build_info())
    w("team.html", build_team())
    w("brand.html", build_brand())
    if D.get("documents"):
        w("documents.html", build_docs())
        if os.path.isdir(os.path.join(ROOT, "docs")):
            shutil.copytree(os.path.join(ROOT, "docs"), os.path.join(OUT, "docs"))
    if os.path.isdir(os.path.join(ROOT, "brand")):
        shutil.copytree(os.path.join(ROOT, "brand"), os.path.join(OUT, "brand"), ignore=shutil.ignore_patterns("README.txt"))
    g = D["general"]
    gev = {"id": "before", "label": g["label"], "about": g["about"], "tasks": g["tasks"]}
    for ev in D["events"] + D["past"] + [gev]:
        w(f'events/{ev["id"]}.html', build_event(ev))
        for t in ev["tasks"]:
            w(f'tasks/{t["id"]}.html', build_task(t, ev))
    w("claude.txt", build_txt())
    w(".nojekyll", "")
    print(f"built {sum(1 for _ in all_tasks())} tasks, {added} new sign-ups merged")


if __name__ == "__main__":
    main()
