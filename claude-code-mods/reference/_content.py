"""Content for the mods and messaging reference. Rendered by
tools/build-mods-reference.py into one index.html per folder.

Where the words come from:
- Names, types and signatures are read from the TypeScript declarations
  Claude Code 2.1.293 writes for mods (types/claude-code.d.ts), extracted
  with the TypeScript compiler into _data/api.json.
- Every summary and field meaning in _data/*.json was written in our own
  words from those declarations, the docs and the binary, then checked by a
  second reader. Anthropic's doc comments are not reproduced.
- The messaging and file-layout pages are written in this file.
- No em or en dashes anywhere.
"""

import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "_data")

POST_TITLE = "Claude Code mods and cross-session messaging"
ROOT_LABEL = "reference"
THREAD_STATUS = "mods and messaging, key by key"
KICKER = "Claude Code 2.1.293 · mods and messaging reference"
FILTER_HINT = "name or word, e.g. toast"
FOOTNOTE = (
    "Names, types and signatures are read from the TypeScript declarations "
    "Claude Code 2.1.293 writes for mods <span class=\"src\">types</span>. "
    "Meanings are written in our own words from those declarations, "
    "Anthropic's documentation <span class=\"src\">docs</span> and the "
    "binary <span class=\"src\">binary</span>; what we could only infer is "
    "marked <span class=\"recon\">inferred</span>. The API is marked early "
    "access and can change in any release."
)


def L(key, type, meaning, notes="", badge="", presence="", placeholder=False):
    return dict(key=key, type=type, meaning=meaning, notes=notes, badge=badge,
                presence=presence, placeholder=placeholder)


def N(key, type, summary, *, folder=None, lede="", groups=(), chips=(), before=(),
      after=(), badge="", presence="", placeholder=False, notes="", tree_label="",
      label=None, **kw):
    if not folder:
        folder = re.sub(r"[^A-Za-z0-9._-]+", "-", key).strip("-")
    d = dict(key=key, type=type, summary=summary, folder=folder, lede=lede,
             groups=list(groups), chips=list(chips), before=list(before),
             after=list(after), badge=badge, presence=presence,
             placeholder=placeholder, notes=notes, tree_label=tree_label,
             label=label or key, node=True)
    d.update(kw)
    return d


def G(title, rows, intro="", id=None, key_col="Key", type_col="Type",
      meaning_col="What it holds", count=True):
    return dict(title=title, rows=list(rows), intro=intro, id=id, key_col=key_col,
                type_col=type_col, meaning_col=meaning_col, count=count)


def P(title, html, id=None, tree=False):
    return dict(title=title, html=html, id=id, tree=tree)


def path_label(trail, node):
    if not trail:
        return ROOT_LABEL
    return node.get("label") or node["key"]


# ---------------------------------------------------------------------------
# helpers over the data files
# ---------------------------------------------------------------------------

def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def code(s):
    return f"<code>{esc(s)}</code>"


def load(prefix):
    """All items from _data/<prefix>-*.json, in file order."""
    items, extra = [], {}
    if not os.path.isdir(DATA):
        return items, extra
    for fn in sorted(os.listdir(DATA)):
        if fn.startswith(prefix + "-") and fn.endswith(".json"):
            with open(os.path.join(DATA, fn), encoding="utf-8") as f:
                d = json.load(f)
            items.extend(d.get("items", []))
            for k, v in d.items():
                if k != "items":
                    extra.setdefault(k, v)
    return items, extra


def field_rows(fields, badge=""):
    rows = []
    for f in fields or []:
        name = f.get("name") or f.get("field") or "?"
        typ = f.get("type") or ""
        meaning = esc(f.get("meaning") or "")
        rows.append(L(name, typ, meaning, badge=badge,
                      presence="optional" if f.get("optional") else ""))
    return rows


def bullets(xs):
    xs = [x for x in (xs or []) if x]
    if not xs:
        return ""
    return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in xs) + "</ul>"


def limits_block(item):
    lim = item.get("limits") or []
    notes = item.get("notes") or []
    blocks = []
    if lim:
        blocks.append(P("Limits", bullets(lim), id="limits"))
    if notes:
        blocks.append(P("Worth knowing", bullets(notes), id="notes"))
    return blocks


ROOT = None  # assembled at the end of this file


def pre(s):
    return f"<pre><code>{esc(s)}</code></pre>" if s else ""


def conf_badge(item):
    c = (item.get("confidence") or "high").lower()
    return "inferred" if c == "low" else ""


# ---------------------------------------------------------------------------
# $ nouns and methods
# ---------------------------------------------------------------------------

NOUN_GROUPS = [
    ("Display", ["ui", "audio"]),
    ("Conversation", ["session", "turn", "prompt", "command", "config"]),
    ("Models, tools and agents", ["model", "tool", "mcp", "agent", "telemetry"]),
    ("The machine", ["fs", "process", "http", "env", "settings", "clock"]),
    ("Memory", ["state", "store"]),
    ("Identity", ["plugin"]),
]


ENGINE_EVENT_NAMES = {i["event"] for i in load("events")[0]}


def method_node(noun, m):
    label = f"$.{noun}.{m['name']}"
    before = []
    if m.get("signature"):
        before.append(P("Signature", pre(m["signature"]), id="signature"))
    if m.get("example"):
        before.append(P("Example", pre(m["example"]), id="example"))
    groups = []
    if m.get("args"):
        groups.append(G("Arguments", field_rows(m["args"]), id="args", key_col="Field"))
    if m.get("result"):
        groups.append(G("What it resolves to", field_rows(m["result"]), id="result", key_col="Field"))
    hook = m.get("hookableAs")
    chips = ["method"]
    if hook and hook != "null":
        chips.append(f"hookable as {esc(hook)}")
    lede = esc(m.get("summary", ""))
    if m.get("resultSummary"):
        lede += " " + esc(m["resultSummary"])
    after = limits_block(m)
    if hook and hook != "null":
        if hook in ENGINE_EVENT_NAMES:
            body = (f"<p>A call of this method raises the engine event {code(hook)}, the same "
                    "event the engine raises for its own work, so another mod hooks it like "
                    f"any engine event: see <a href=\"../../../events/{esc(hook)}/\">{esc(hook)}</a> "
                    "for its input and what a hook may answer.</p>")
        else:
            body = (f"<p>Every call of this method is also the op event {code(hook)}: another "
                    f"mod can hook it with <code>on('{esc(hook)}', ...)</code> to watch, "
                    "rewrite or refuse the call. A hook there answers "
                    "<code>{ value }</code> or <code>{ deny }</code>. "
                    f"See <a href=\"../../../events/#op-events\">events raised by $ calls</a>.</p>")
        after.insert(0, P("Hooking it", body, id="hooking"))
    return N(m["name"], "method", esc(m.get("summary", "")), folder=m["name"], label=label,
             h1=f'<span class="key">{esc(label)}</span>', title=label,
             chips=chips, lede=lede, before=before, groups=groups, after=after,
             badge=conf_badge(m))


def noun_node(item):
    noun = item["noun"]
    label = f"$.{noun}"
    rows = [method_node(noun, m) for m in item.get("methods", [])]
    for r in rows:
        r["type"] = "method"
    return N(noun, "noun", esc(item.get("summary", "")), folder=noun, label=label,
             h1=f'<span class="key">{esc(label)}</span>', title=label,
             chips=["noun", f"{len(rows)} methods"], lede=esc(item.get("summary", "")),
             groups=[G("Methods", rows, id="methods", key_col="Method", meaning_col="What it does")],
             after=limits_block(item))


def engine_node():
    items, _ = load("nouns")
    by = {i["noun"]: i for i in items}
    groups = []
    seen = set()
    for title, names in NOUN_GROUPS:
        rows = [noun_node(by[n]) for n in names if n in by]
        seen.update(n for n in names if n in by)
        if rows:
            groups.append(G(title, rows, key_col="Noun", meaning_col="What it reaches"))
    rest = [noun_node(i) for i in items if i["noun"] not in seen]
    if rest:
        groups.append(G("Other", rest, key_col="Noun"))
    total = sum(len(i.get("methods", [])) for i in items)
    return N("$", "interface", f"The engine interface every hook receives: {len(items)} nouns, {total} methods.",
             folder="engine", label="$", h1='<span class="key">$</span>', title="$, the engine interface",
             chips=["interface", f"{len(items)} nouns", f"{total} methods"],
             lede=("Everything a hook does outside its own code goes through <code>$</code>, "
                   "spelled noun then method. The engine serves each call; most calls are also "
                   "events another mod can hook. Names and signatures are read from the types "
                   "Claude Code 2.1.293 writes; meanings are ours."),
             groups=groups)


# ---------------------------------------------------------------------------
# events
# ---------------------------------------------------------------------------

EVENT_FAMILIES = [
    ("Tools", "tool."), ("Interface", "ui."), ("Prompt", "prompt."), ("Session", "session."),
    ("Turn", "turn."), ("Commands and config", ("command.", "config.")),
    ("Agents, skills and attribution", ("agent.", "skill.", "attribution.")),
    ("Plugins and the engine", ("plugin.", "engine.")), ("Telemetry", "telemetry."),
]


def event_node(item, classic=False, base_fields=None):
    name = item["event"]
    chips = ["classic event" if classic else "engine event"]
    if item.get("gating"):
        chips.append("gating")
    if item.get("streaming"):
        chips.append("streaming")
    before = []
    if item.get("raisedWhen"):
        before.append(P("When it fires", f"<p>{esc(item['raisedWhen'])}</p>", id="when"))
    can = [(k, item.get(k)) for k in ("observe", "rewrite", "answer") if item.get(k)]
    if can:
        before.append(P("What a hook can do", "<ul>" + "".join(
            f"<li><strong>{k.capitalize()}.</strong> {esc(v)}</li>" for k, v in can) + "</ul>", id="can"))
    groups = []
    if item.get("matcher"):
        groups.append(G("Matcher fields", [L(m.get("name", "?"), "matcher", esc(m.get("meaning", "")))
                                           for m in item["matcher"]], id="matcher", key_col="Field",
                        type_col="Kind", meaning_col="What it selects"))
    if item.get("input"):
        groups.append(G("Input: e", field_rows(item["input"]), id="input", key_col="Field"))
    if classic and base_fields:
        groups.append(G("Base fields every classic event carries", field_rows(base_fields),
                        id="base", key_col="Field"))
    if item.get("result"):
        groups.append(G("Result", field_rows(item["result"]), id="result", key_col="Field"))
    return N(name, "event", esc(item.get("summary", "")), folder=name, label=name,
             h1=f'<span class="key">{esc(name)}</span>', title=f"{name} event",
             chips=chips, lede=esc(item.get("summary", "")), before=before, groups=groups,
             after=limits_block(item), badge=conf_badge(item))


def events_node():
    eng, _ = load("events")
    cls, cx = load("classic")
    base = cx.get("baseFields")
    groups = []
    used = set()
    for title, pref in EVENT_FAMILIES:
        prefs = pref if isinstance(pref, tuple) else (pref,)
        rows = [event_node(i) for i in eng if i["event"].startswith(prefs) and i["event"] not in used]
        used.update(i["event"] for i in eng if i["event"].startswith(prefs))
        if rows:
            groups.append(G(title, rows, key_col="Event", type_col="Kind", meaning_col="What it is"))
    left = [event_node(i) for i in eng if i["event"] not in used]
    if left:
        groups.append(G("Other engine events", left, key_col="Event"))
    # op events: one row per hookable method, linking to its page
    nouns, _ = load("nouns")
    op_rows = []
    for n in nouns:
        for m in n.get("methods", []):
            h = m.get("hookableAs")
            if h and h != "null" and h not in ENGINE_EVENT_NAMES:
                op_rows.append(L(h, "op event",
                                 f'Raised by <a href="../engine/{esc(n["noun"])}/{esc(m["name"])}/">'
                                 f'<code>$.{esc(n["noun"])}.{esc(m["name"])}</code></a>. {esc(m.get("summary", ""))}'))
    if op_rows:
        groups.append(G("Events raised by $ calls", op_rows, id="op-events", key_col="Event", type_col="Kind",
                        meaning_col="Raised by",
                        intro="Every call a mod makes on <code>$</code> that the engine serves is itself an event, named after its noun and method. A hook on one answers <code>{ value }</code> or <code>{ deny }</code>, so a mod earlier in the chain can watch, rewrite or refuse the calls of mods after it."))
    if cls:
        groups.append(G("Classic events: what settings hooks receive", [event_node(i, True, base) for i in cls],
                        id="classic", key_col="Event", type_col="Kind", meaning_col="What it is",
                        intro="Each settings-hook event is also a function-hook event named <code>classic.&lt;Event&gt;</code>. Its <code>e</code> is the JSON a settings hook reads on stdin."))
    n_eng, n_cls = len(eng), len(cls)
    return N("events", "events", f"Every event a hook can register on: {n_eng} engine events, {len(op_rows)} raised by $ calls, {n_cls} classic.",
             folder="events", label="events", h1='<span class="key">events</span>', title="Events a mod can hook",
             chips=[f"{n_eng} engine", f"{len(op_rows)} op events", f"{n_cls} classic"],
             lede=("A hook registers with <code>on(event, matcher?, hook)</code>. These are the "
                   "names it can use. Engine events are raised by Claude Code itself; op events "
                   "by a mod's own <code>$</code> calls; classic events mirror the settings hooks."),
             groups=groups)


# ---------------------------------------------------------------------------
# drawing: render sites and elements
# ---------------------------------------------------------------------------

def site_node(item):
    name = item["component"]
    chips = ["render site"] + [esc(s) for s in item.get("surfaces", [])]
    before = []
    if item.get("requestId"):
        before.append(P("Which instance", f"<p><code>e.requestId</code> here: {esc(item['requestId'])}</p>", id="request"))
    if item.get("result"):
        before.append(P("What a hook returns", f"<p>{esc(item['result'])}</p>", id="returns"))
    return N(name, "site", esc(item.get("summary", "")), folder=name, label=name,
             h1=f'<span class="key">{esc(name)}</span>', title=f"{name} render site",
             chips=chips, lede=esc(item.get("summary", "")), before=before,
             groups=[G("Props: e.props", field_rows(item.get("props")), id="props", key_col="Prop")] if item.get("props") else [],
             after=limits_block(item), badge=conf_badge(item))


def element_node(item):
    name = item["element"]
    chips = ["element"] + [esc(s) for s in item.get("surfaces", [])]
    before = []
    if item.get("events"):
        before.append(P("Events it raises", f"<p>{esc(item['events'])}</p>", id="events"))
    return N(name, "element", esc(item.get("summary", "")), folder=name, label=name,
             h1=f'<span class="key">{esc(name)}</span>', title=f"{name} element",
             chips=chips, lede=esc(item.get("summary", "")), before=before,
             groups=[G("Props", field_rows(item.get("props")), id="props", key_col="Prop")] if item.get("props") else [],
             after=limits_block(item), badge=conf_badge(item))


SURFACES = ["terminal", "desktop", "vscode", "mobile"]


def sites_node():
    items, _ = load("sites")
    return N("sites", "sites", f"The {len(items)} places a ui.render hook can draw or redraw.",
             folder="sites", label="sites", h1='<span class="key">sites</span>', title="Render sites",
             chips=[f"{len(items)} sites"],
             lede=("A <code>ui.render</code> hook names a component in its matcher, such as "
                   "<code>{ component: 'Pane' }</code>, and answers with a tree, with "
                   "<code>next</code> and rewritten props, or with <code>next(e)</code> to leave "
                   "the engine's drawing alone."),
             groups=[G("Render sites", [site_node(i) for i in items], key_col="Component", meaning_col="What it is")])


def elements_node():
    items, _ = load("elements")
    matrix = "<div class=\"table-scroll\"><table><thead><tr><th>Element</th>" + "".join(f"<th>{s}</th>" for s in SURFACES) + "</tr></thead><tbody>"
    for i in items:
        matrix += f"<tr><td><code>{esc(i['element'])}</code></td>" + "".join(
            f"<td>{'yes' if s in i.get('surfaces', []) else ''}</td>" for s in SURFACES) + "</tr>"
    matrix += "</tbody></table></div>"
    return N("elements", "elements", f"The {len(items)} elements a drawing is built from, and which surface has each.",
             folder="elements", label="elements", h1='<span class="key">elements</span>', title="Elements",
             chips=[f"{len(items)} elements", "4 surfaces"],
             lede=("Elements are not globals: a render hook takes them from the surface's own "
                   "table, <code>const { Box, Text } = $.ui.resolve(e)</code>. The table differs "
                   "per surface."),
             before=[P("Which surface has which element", matrix, id="matrix")],
             groups=[G("Elements", [element_node(i) for i in items], key_col="Element", meaning_col="What it draws")])


# ---------------------------------------------------------------------------
# testing kit
# ---------------------------------------------------------------------------

def testing_node():
    items, extra = load("testing")
    rows = []
    for it in items:
        name = it.get("export", "?")
        if it.get("members"):
            mrows = [L(m.get("name", "?"), "member", esc(m.get("meaning", "")) +
                       (f"<div class=\"note\"><code>{esc(m['signature'])}</code></div>" if m.get("signature") else ""),
                       presence="optional" if m.get("optional") else "") for m in it["members"]]
            before = [P("Signature", pre(it.get("signature", "")), id="signature")] if it.get("signature") else []
            folder = re.sub(r"[^A-Za-z0-9_-]+", "-", name)
            if it.get("kind") == "type":
                folder = "type-" + folder  # the value mock and the type Mock differ only by case
            rows.append(N(name, it.get("kind", "export"), esc(it.get("summary", "")), folder=folder,
                          label=name, h1=f'<span class="key">{esc(name)}</span>', title=f"{name}, claude-code/testing",
                          chips=[esc(it.get("kind", "export"))], lede=esc(it.get("summary", "")), before=before,
                          groups=[G("Members", mrows, key_col="Member", type_col="Kind", meaning_col="What it does")],
                          after=limits_block(it), badge=conf_badge(it)))
        else:
            rows.append(L(name, it.get("kind", "export"), esc(it.get("summary", "")) +
                          (f"<div class=\"note\"><code>{esc(it['signature'])}</code></div>" if it.get("signature") else ""),
                          badge=conf_badge(it)))
    lede = esc(extra.get("summary", "")) or "The kit a mod's tests import, run by claude plugin test."
    return N("testing", "module", "claude-code/testing: the kit a mod's *.test.ts files import.",
             folder="testing", label="claude-code/testing", h1='<span class="key">claude-code/testing</span>',
             title="claude-code/testing", chips=["module", f"{len(items)} exports"], lede=lede,
             groups=[G("Exports", rows, key_col="Export", type_col="Kind", meaning_col="What it is")],
             after=[P("Limits", bullets(extra.get("limits")), id="limits")] if extra.get("limits") else [])


# ---------------------------------------------------------------------------
# anatomy pages (files, module, messaging): from _data/anatomy-*.json
# ---------------------------------------------------------------------------

def anatomy_node(key, folder, label, title, lede, chips, data_file):
    path = os.path.join(DATA, data_file)
    pages = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            pages = json.load(f).get("pages", [])
    rows = []
    for p in pages:
        before = []
        if p.get("path"):
            before.append(P("Where", f"<p><code>{esc(p['path'])}</code></p>", id="where"))
        if p.get("example"):
            before.append(P("Example", pre(p["example"]), id="example"))
        frows = []
        for fld in p.get("fields", []):
            note = esc(fld.get("notes", "")) if fld.get("notes") else ""
            frows.append(L(fld.get("name", "?"), fld.get("type", ""), esc(fld.get("meaning", "")), notes=note,
                           presence="optional" if fld.get("optional") else ""))
        rows.append(N(p.get("title") or p["id"], "page", esc(p.get("summary", "")), folder=p["id"],
                      label=p.get("title") or p["id"], h1=esc(p.get("title") or p["id"]),
                      title=p.get("title") or p["id"], lede=esc(p.get("summary", "")), before=before,
                      groups=[G("Fields", frows, key_col="Key")] if frows else [],
                      after=[P("Worth knowing", bullets(p.get("notes")), id="notes")] if p.get("notes") else []))
    return N(key, "section", lede, folder=folder, label=label, h1=esc(title), title=title,
             chips=chips + [f"{len(rows)} pages"], lede=lede,
             groups=[G("Pages", rows, key_col="Page", type_col="Kind", meaning_col="What it covers")] if rows else [])


def table_node(key, folder, title, lede, cols, rows_data, intro=""):
    head = "".join(f"<th>{esc(c[1])}</th>" for c in cols)
    # a long unbroken token (an env var name) may break anywhere, so it cannot widen its column
    cell = lambda v: re.sub(r"\S{20,}", lambda m: f'<span class="tok">{m.group(0)}</span>', esc(v))
    body = "".join("<tr>" + "".join(f"<td>{cell(r.get(c[0], ''))}</td>" for c in cols) + "</tr>" for r in rows_data)
    if len(cols) >= 6:
        # too many columns for the text width: one card per row, the first column its title
        body = "".join(
            f'<div class="rowcard"><p class="rowcard-title">{cell(r.get(cols[0][0], ""))}</p><dl>'
            + "".join(f"<dt>{esc(c[1])}</dt><dd>{cell(r.get(c[0], '')) or '&nbsp;'}</dd>" for c in cols[1:])
            + "</dl></div>" for r in rows_data)
        html = (f"<p>{intro}</p>" if intro else "") + f'<div class="rowcards">{body}</div>'
    else:
        html = (f"<p>{intro}</p>" if intro else "") + f"<div class=\"table-scroll\"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    return N(key, "table", lede, folder=folder, label=key, h1=esc(title), title=title, lede=lede,
             chips=[f"{len(rows_data)} rows"], before=[P(None, html)])


def cross_nodes():
    path = os.path.join(DATA, "anatomy-cross.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    out = []
    if d.get("limits"):
        out.append(table_node("limits", "limits", "Limits",
                              "Every numeric limit, timeout, cap and rate we found for mods and messaging, with where the number comes from.",
                              [("area", "Area"), ("what", "What"), ("value", "Value"), ("provenance", "From"), ("notes", "Notes")],
                              d["limits"], "Provenance: <code>types</code> is the d.ts, <code>docs</code> the documentation, <code>binary</code> a constant in the code, <code>server</code> a default that a server-side flag can change without a release."))
    if d.get("versions"):
        out.append(table_node("versions", "versions", "Versions",
                              "What each Claude Code version added for mods and messaging.",
                              [("version", "Version"), ("added", "What it added"), ("source", "Source")], d["versions"]))
    if d.get("where"):
        out.append(table_node("where", "where", "Where it runs",
                              "Where hooks run, where drawing shows, and which sessions can message which.",
                              [("place", "Place"), ("hooks", "Hooks run"), ("drawing", "Drawing shows"), ("receive", "Receives messages"),
                               ("sendLocal", "Messages local sessions"), ("sendRemote", "Reaches other machines"), ("notes", "Notes")], d["where"]))
    return out


# ---------------------------------------------------------------------------
# root
# ---------------------------------------------------------------------------

def build_root():
    files = anatomy_node("files", "files", "files", "A mod's files",
                         "Every file a mod is made of, every field in them, and the settings and environment variables that govern mods.",
                         ["anatomy"], "anatomy-files.json")
    module = anatomy_node("module", "module", "claude-code module", "The claude-code module",
                          "What a hooks module imports from 'claude-code', the types it meets, and the globals it runs with.",
                          ["anatomy"], "anatomy-module.json")
    messaging = anatomy_node("messaging", "messaging", "messaging", "Cross-session messaging, key by key",
                             "The tools, listings, envelope, registry record, socket frames, addresses, settings and limits of cross-session messaging.",
                             ["anatomy"], "anatomy-messaging.json")
    groups = [
        G("Start here", [files, module], intro="What a mod is made of before any of it runs.",
          key_col="Page", type_col="Kind", meaning_col="What it covers"),
        G("The API a mod uses", [engine_node(), events_node(), sites_node(), elements_node(), testing_node()],
          intro="Generated from the types Claude Code 2.1.293 writes for mods; every summary in our own words.",
          key_col="Page", type_col="Kind", meaning_col="What it covers"),
        G("Cross-session messaging", [messaging], key_col="Page", type_col="Kind", meaning_col="What it covers"),
    ]
    cross = cross_nodes()
    if cross:
        groups.append(G("Across both", cross, key_col="Page", type_col="Kind", meaning_col="What it covers"))
    return N(ROOT_LABEL, "reference", "Claude Code mods and cross-session messaging, key by key.",
             folder="", title="Mods and messaging reference",
             h1="Mods and messaging, key by key",
             description=("A key-by-key reference to Claude Code 2.1.293 mods and cross-session "
                          "messaging: a mod's files, the claude-code module, the 21 nouns and 81 "
                          "methods of $, every event, render site and element, the test kit, and "
                          "the structures messaging uses."),
             chips=["Claude Code 2.1.293", "early access API"],
             lede=("The reference behind <a href=\"../\">Claude Code mods and cross-session "
                   "messaging</a>. One page per file, noun, method, event, render site, element "
                   "and messaging structure, each listing its fields with what they hold."),
             before=[P("How to read it", (
                 "<ul>"
                 "<li><strong>Names, types and signatures</strong> come from the TypeScript "
                 "declarations Claude Code 2.1.293 writes for mods, extracted with the TypeScript "
                 "compiler. They are the API's own contract.</li>"
                 "<li><strong>Every meaning is ours</strong>, written from those declarations, "
                 "the documentation and the binary, then checked by a second reader. Rows marked "
                 "<span class=\"recon\">inferred</span> could not be fully confirmed.</li>"
                 "<li><strong>The API is early access.</strong> It can change in any release; a "
                 "mod's editor gets the current declarations in <code>.claude-plugin/types/</code>.</li>"
                 "</ul>"), id="read")],
             groups=groups,
             after=[P("Folder map", "", id="map", tree=True)],
             toc=True, filter=True)


ROOT = build_root()
