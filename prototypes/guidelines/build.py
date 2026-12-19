"""Build the guidelines prototype from the Markdown files in content/.

    python build.py    check the content, then write the pages to site/

Stops without writing anything if a check fails. Uses only the Python standard library.
Front matter is a small subset of YAML; see README.md.
"""
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content"
OUT = HERE / "site"
GLOSSARY = HERE.parent / "glossary" / "terms.json"
GLOSSARY_PAGE = "../../glossary/index.html"

LEVELS = ["Basic", "Intermediate", "Advanced"]
REVIEW = [
    ("reach", "Reach", "How many people it helps"),
    ("impact", "Impact", "How much it matters to the people it helps"),
    ("cost", "Cost", "How much effort it takes to build"),
    ("implemented", "Implemented", "Whether any product does it yet"),
    ("testable", "Testable", "Whether a tester can give a clear pass or fail"),
]
V1_CONFORMANCE = ["Requirement", "Best Practice"]
NEEDS = ["Vision", "Hearing", "Physical", "Cognitive", "Speech"]
RESPONSIBILITY = ["Designer", "Developer", "Platform Owner"]
LINK = re.compile(r"\[([^\]]+)\]\((https://[^)]+)\)")
FEEDBACK = "https://docs.google.com/forms/d/e/1FAIpQLScDzfwDg7QkALQpBUcLN0_e98N1JuW69kF8vFD1XDPMyIB57w/viewform"
esc = html.escape


# ---------- reading ----------

def parse_front(path):
    """Split a file into (front matter dict, body). Supports only:
    key: value | key: [a, b] | key: followed by indented "sub: value" or "- item" lines."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        sys.exit(f"{path.name}: must start with front matter between --- lines")
    meta, key = {}, None
    for n, line in enumerate(m.group(1).split("\n"), 2):
        where = f"{path.name} line {n}"
        if not line.strip():
            continue
        if line.startswith("  "):
            item = line.strip()
            if key is None:
                sys.exit(f"{where}: indented line with no key above it")
            if item.startswith("- "):
                if not isinstance(meta[key], list):
                    sys.exit(f"{where}: list item under a mapping")
                meta[key].append(item[2:].strip())
            elif ": " in item:
                if not isinstance(meta[key], dict) or meta[key] is None:
                    sys.exit(f"{where}: mapping entry under a list")
                k, v = item.split(": ", 1)
                meta[key][k] = v.strip()
            else:
                sys.exit(f"{where}: can't read {item!r}")
            continue
        if ":" not in line:
            sys.exit(f"{where}: expected key: value")
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if k in meta:
            sys.exit(f"{where}: {k} appears twice")
        if v == "":
            # The first indented line decides list or mapping.
            nxt = next((l.strip() for l in m.group(1).split("\n")[n - 1:] if l.strip()), "")
            meta[k] = [] if nxt.startswith("- ") else {}
            key = k
        elif v.startswith("["):
            if not v.endswith("]"):
                sys.exit(f"{where}: inline list must end with ]")
            meta[k] = [x.strip() for x in v[1:-1].split(",") if x.strip()]
            key = None
        else:
            meta[k] = v
            key = None
    return meta, m.group(2).strip()


def load_dir(name):
    items = {}
    for p in sorted((CONTENT / name).glob("*.md")):
        meta, body = parse_front(p)
        meta["body"] = body
        meta["file"] = f"content/{name}/{p.name}"
        if meta.get("id") != p.stem:
            sys.exit(f"{meta['file']}: id must match the file name ({p.stem})")
        items[p.stem] = meta
    return items


# ---------- checking ----------

def check(sections, criteria, examples, refs):
    errors = []
    required = ["id", "shortName", "section", "statement", "v1Conformance", "v1Experimental", "accessNeed", "platform",
                "responsibility", "references"]
    allowed = {"v1Conformance": V1_CONFORMANCE, "accessNeed": NEEDS, "responsibility": RESPONSIBILITY}
    for c in criteria.values():
        f = c["file"]
        errors += [f"{f}: missing {k}" for k in required if k not in c]
        if c.get("section") not in sections:
            errors.append(f"{f}: unknown section {c.get('section')!r}")
        elif c["id"] not in sections[c["section"]]["criteria"]:
            errors.append(f"{f}: not listed in its section's criteria")
        for k, values in allowed.items():
            errors += [f"{f}: {k} {v!r} must be one of {', '.join(values)}" for v in c.get(k, []) if v not in values]
        if c.get("v1Experimental") not in ("yes", "no"):
            errors.append(f"{f}: v1Experimental must be yes or no")
        if "level" in c or "review" in c:
            if c.get("level") not in LEVELS:
                errors.append(f"{f}: level must be one of {', '.join(LEVELS)}")
            if set(c.get("review", {})) != {k for k, _, _ in REVIEW}:
                errors.append(f"{f}: review needs exactly {', '.join(k for k, _, _ in REVIEW)}")
    for s in sections.values():
        errors += [f"{s['file']}: missing {k}" for k in ("title", "topic", "order", "criteria", "sectionTags") if k not in s]
        errors += [f"{s['file']}: unknown criterion {i!r}" for i in s.get("criteria", []) if i not in criteria]
    for e in examples.values():
        errors += [f"{e['file']}: meets unknown criterion {i!r}" for i in e.get("meets", []) if i not in criteria]
    for item in [*criteria.values(), *examples.values()]:
        errors += [f"{item['file']}: unknown reference {r!r}" for r in item.get("references", []) if r not in refs]
    for rid, v in refs.items():
        if " | " not in v or not v.rsplit(" | ", 1)[1].startswith("https://"):
            errors.append(f"content/references.md: {rid} must be 'Title | https://...'")
    return errors


# ---------- writing ----------

class Glossary:
    """Finds glossary terms in text. Every term and alias is matched, longest first."""

    def __init__(self, data):
        self.sources = data["sources"]
        self.terms = {t["id"]: t for t in data["terms"]}
        self.ids = {}
        for t in data["terms"]:
            for name in [t["term"], *t.get("aliases", [])]:
                self.ids[name if name.isupper() else name.lower()] = t["id"]
        names = sorted(self.ids, key=len, reverse=True)
        # Abbreviations such as AT match in capitals only, so "at" is left alone.
        parts = [re.escape(n) if n.isupper() else f"(?i:{re.escape(n)})" for n in names]
        self.pattern = re.compile(r"(?<![\w-])(?:" + "|".join(parts) + r")(?![\w-])")

    def id_for(self, text):
        return self.ids.get(text) or self.ids[text.lower()]

    def link(self, text, seen, skip=()):
        """Escape text and link each term the first time it appears. seen collects the IDs used."""
        out, pos = [], 0
        for m in self.pattern.finditer(text):
            tid = self.id_for(m.group())
            if tid in seen or tid in skip:
                continue
            seen.add(tid)
            out += [esc(text[pos:m.start()]), f'<a class="term" href="{GLOSSARY_PAGE}#{tid}" aria-describedby="tip-{tid}">',
                    esc(m.group()), "</a>"]
            pos = m.end()
        return "".join(out) + esc(text[pos:])

    def tip(self, tid):
        """The tooltip's text: a definition if the glossary holds one, otherwise whose definition it uses."""
        t = self.terms[tid]
        if "definition" in t:
            text, source = t["definition"], "MSF draft definition, not approved"
        else:
            d = t["definitionFrom"]
            name = self.sources[d["source"]]["name"]
            if "quote" in t:
                the = "the " if d["source"] == "msf" else ""
                origin = f", from {t['quoteOrigin']}" if "quoteOrigin" in t else ""
                text, source = f"“{t['quote']}”", f"Quoted from {the}{name}{origin}"
                if t.get("notes"):
                    source += ". The glossary adds a draft note on XR"
            else:
                text = " ".join([f"Uses the {name} definition of “{d['label']}”.", *t.get("notes", [])[:1]])
                source = "The glossary entry links to the definition"
        return (f'<div hidden id="tip-{tid}"><strong>{esc(t["term"])}</strong> <span>{esc(text)}</span> '
                f'<span class="tip-source">{esc(source)}.</span></div>')


def inline(text, gloss, skip=()):
    """Escape text, turn [label](https://...) into links, and link glossary terms."""
    out, pos, seen = [], 0, set()
    for m in LINK.finditer(text):
        out += [gloss.link(text[pos:m.start()], seen, skip), f'<a href="{esc(m.group(2))}">{esc(m.group(1))}</a>']
        pos = m.end()
    out.append(gloss.link(text[pos:], seen, skip))
    return "".join(out)


def paras(body, gloss):
    return "\n".join(f"<p>{inline(p.strip(), gloss)}</p>" for p in re.split(r"\n\s*\n", body) if p.strip())


def ref_link(refs, rid):
    title, url = refs[rid].rsplit(" | ", 1)
    return f'<a href="{esc(url)}">{esc(title)}</a>'


def flags_html(item, gloss):
    if not item.get("flags"):
        return ""
    lis = "".join(f"<li>{inline(x, gloss)}</li>" for x in item["flags"])
    return f'<div class="note"><h2 class="small">Open questions</h2><ul>{lis}</ul></div>'


def page(template, gloss, title, body, name):
    nav = [("index.html", "Prototype home"), ("criteria.html", "Criteria"), ("example-cosmonious-high.html", "Example"),
           ("levels.html", "Levels"), (GLOSSARY_PAGE, "Glossary")]
    lis = []
    for href, text in nav:
        # aria-current="true" marks Criteria as the current area on section and criterion pages.
        inside = href == "criteria.html" and name.startswith(("section-", "criterion-"))
        current = ' aria-current="page"' if href == name else ' aria-current="true"' if inside else ""
        lis.append(f'<li><a href="{href}"{current}>{text}</a></li>')
    tips = "\n".join(gloss.tip(t) for t in gloss.terms if f'aria-describedby="tip-{t}"' in body)
    return (template.replace("{{title}}", esc(title) + " – Guidelines prototype")
            .replace("{{class}}", "wide" if name == "criteria.html" else "page")
            .replace("{{nav}}", f'<nav aria-label="Prototype"><ul class="nav" role="list">{"".join(lis)}</ul></nav>')
            .replace("{{body}}", body).replace("{{tips}}", tips))


def filter_url(key, value):
    return "criteria.html?" + urlencode({key: value})


def path_of(section):
    return [section["topic"], *([section["subtopic"]] if section.get("subtopic") else [])]


def breadcrumb(section, last=None):
    parts = ['<a href="criteria.html">Criteria</a>',
             f'<a href="{esc(filter_url("topic", section["topic"]))}">{esc(section["topic"])}</a>',
             *map(esc, path_of(section)[1:])]
    if last:
        parts += [f'<a href="section-{section["id"]}.html">{esc(section["title"])}</a>', f'<span aria-current="page">{esc(last)}</span>']
    else:
        parts.append(f'<span aria-current="page">{esc(section["title"])}</span>')
    return '<nav aria-label="Breadcrumb"><ol class="crumbs">' + "".join(f"<li>{p}</li>" for p in parts) + "</ol></nav>"


def v1_label(c):
    return (", ".join(c["v1Conformance"]) or "Not labeled") + (" ⭐ Experimental" if c["v1Experimental"] == "yes" else "")


def tags_dl(c):
    rows = []
    for label, key, param in (("Access need", "accessNeed", "need"), ("Platform", "platform", None),
                              ("Responsibility", "responsibility", "resp")):
        links = [f'<a href="{esc(filter_url(param, v))}">{esc(v)}</a>' if param else esc(v) for v in c[key]]
        rows.append(f"<div><dt>{label}</dt><dd>{', '.join(links) or 'Not recorded'}</dd></div>")
    return "".join(rows)


def level_html(c):
    if "level" not in c:
        return '<h2>Level</h2>\n<p>Not drafted yet. <a href="levels.html">See how levels could work</a>.</p>'
    review = "".join(f'<tr><th scope="row">{label}<span class="hint">{hint}</span></th><td>{esc(c["review"][k])}</td></tr>'
                     for k, label, hint in REVIEW)
    return f"""<h2>Level <span class="flag">illustrative, not reviewed</span></h2>
<p class="level">{esc(c["level"])}</p>
<table>
<caption>Review inputs behind the level (illustrative, not reviewed)</caption>
<thead><tr><th scope="col">Input</th><th scope="col">Value</th></tr></thead>
<tbody>{review}</tbody>
</table>
<p><a href="levels.html">Compare levels with the version 1.0 labels</a>.</p>"""


def criterion_page(c, section, criteria, examples, refs, gloss):
    order = section["criteria"]
    i = order.index(c["id"])
    met_by = [e for e in examples.values() if c["id"] in e.get("meets", [])]
    ex = ("<ul>" + "".join(f'<li><a href="example-{e["id"]}.html">{esc(e["title"])}</a></li>' for e in met_by) + "</ul>"
          if met_by else "<p>No examples listed yet.</p>")
    pager = []
    if i > 0:
        p = criteria[order[i - 1]]
        pager.append(f'<li>Previous: <a href="criterion-{p["id"]}.html">{esc(p["shortName"])}</a></li>')
    if i < len(order) - 1:
        n = criteria[order[i + 1]]
        pager.append(f'<li>Next: <a href="criterion-{n["id"]}.html">{esc(n["shortName"])}</a></li>')
    pager_html = ('<nav aria-label="Criteria in this section"><ul class="pager" role="list">' + "".join(pager) + "</ul></nav>"
                  if pager else "")
    drafted = " The short name was drafted with Claude and not reviewed." if c.get("shortNameDrafted") == "yes" else ""
    reflist = ("<ul>" + "".join(f"<li>{ref_link(refs, r)}</li>" for r in c["references"]) + "</ul>"
               if c["references"] else "<p>None recorded.</p>")
    return f"""{breadcrumb(section, c["shortName"])}
<h1>{esc(section["title"])}: {esc(c["shortName"])}</h1>
<p class="meta">Criterion ID: <code>{esc(c["id"])}</code> (prototype only).{drafted}</p>
<blockquote class="statement"><p>{inline(c["statement"], gloss, c.get("notGlossary", []))}</p></blockquote>
{paras(c["body"], gloss)}
{level_html(c)}
<p>Version 1.0 label: {esc(v1_label(c))}</p>
<h2>Tags <span class="flag">copied from the section, not reviewed</span></h2>
<dl class="key">{tags_dl(c)}</dl>
<h2>References <span class="flag">copied from the section, not reviewed</span></h2>
{reflist}
<h2>Examples that meet this criterion</h2>
{ex}
{flags_html(c, gloss)}
<h2>Feedback</h2>
<p><a href="{FEEDBACK}">Send feedback on this criterion</a> through the group's feedback form. Please name the criterion ID.</p>
{pager_html}"""


def grouped(section, criteria):
    """The section's criteria as (subsection title or "", [criteria]) in order."""
    groups = []
    for c in (criteria[i] for i in section["criteria"]):
        sub = c.get("subsection", "")
        if not groups or groups[-1][0] != sub:
            groups.append((sub, []))
        groups[-1][1].append(c)
    return groups


def criterion_item(c, gloss, attrs=""):
    """One criterion in a list: name, statement and version 1.0 label."""
    return (f'<li{attrs}><p class="name"><a href="criterion-{c["id"]}.html">{esc(c["shortName"])}</a></p>'
            f'<p>{inline(c["statement"], gloss, c.get("notGlossary", []))}</p>'
            f'<p class="meta">Version 1.0 label: {esc(v1_label(c))}</p></li>')


def section_page(s, criteria, gloss):
    lists = "".join((f"<h3>{esc(sub)}</h3>" if sub else "")
                    + f'<ul class="crit" role="list">{"".join(criterion_item(c, gloss) for c in items)}</ul>'
                    for sub, items in grouped(s, criteria))
    return f"""{breadcrumb(s)}
<h1>{esc(s["title"])}</h1>
{paras(s["body"], gloss)}
<h2>Criteria</h2>
{lists}
<h2>As recorded in the working document</h2>
<p>Tags line for the whole section: {esc(s["sectionTags"])}</p>
{flags_html(s, gloss)}"""


def checkboxes(legend, key, values):
    """A group of filter checkboxes. Choices in one group widen the results; different groups narrow them."""
    boxes = "".join(f'<label><input type="checkbox" name="{key}" value="{esc(v)}"> {esc(v)}</label>' for v in values)
    return f"<fieldset><legend>{legend}</legend>{boxes}</fieldset>"


def criteria_page(sections, criteria, gloss):
    topics = list(dict.fromkeys(s["topic"] for s in sections.values()))
    out = []
    for topic in topics:
        blocks = []
        for s in (x for x in sections.values() if x["topic"] == topic):
            groups = []
            for sub, items in grouped(s, criteria):
                lis = []
                for c in items:
                    words = " ".join([c["shortName"], c["statement"], s["title"], sub, *path_of(s)])
                    data = {"topic": topic, "need": "|".join(c["accessNeed"]), "resp": "|".join(c["responsibility"]),
                            "label": "|".join(c["v1Conformance"]) or "Not labeled", "exp": c["v1Experimental"], "words": words.lower()}
                    lis.append(criterion_item(c, gloss, "".join(f' data-{k}="{esc(v)}"' for k, v in data.items())))
                groups.append('<div class="group">' + (f"<h4>{esc(sub)}</h4>" if sub else "")
                              + f'<ul class="crit" role="list">{"".join(lis)}</ul></div>')
            where = f' <span class="hint">{esc(s["subtopic"])}</span>' if s.get("subtopic") else ""
            blocks.append(f'<div class="group"><h3><a href="section-{s["id"]}.html">{esc(s["title"])}</a>{where}</h3>{"".join(groups)}</div>')
        out.append(f'<section class="group"><h2>{esc(topic)}</h2>{"".join(blocks)}</section>')
    used = lambda key, values: [v for v in values if any(v in c[key] for c in criteria.values())]
    labels = used("v1Conformance", V1_CONFORMANCE) + (["Not labeled"] if any(not c["v1Conformance"] for c in criteria.values()) else [])
    return f"""<h1>Criteria</h1>
<p>{len(criteria)} criteria from {len(sections)} sections. Underlined words with dots are glossary terms: hover over one, or reach it with the Tab key, to see what it means.</p>
<div class="browse">
<form id="filters" role="search" aria-label="Filter criteria" hidden>
<label class="search" for="q">Search criteria</label>
<input type="search" id="q" name="q" autocomplete="off">
<details open>
<summary>Filters</summary>
{checkboxes("Topic", "topic", topics)}
{checkboxes("Access need", "need", used("accessNeed", NEEDS))}
{checkboxes("Responsibility", "resp", used("responsibility", RESPONSIBILITY))}
{checkboxes("Version 1.0 label", "label", labels)}
<fieldset><legend>Experimental</legend><label><input type="checkbox" name="exp" value="yes"> Only ⭐ experimental</label></fieldset>
<p class="hint">Access need, responsibility and label come from each section's Tags line. They haven't been reviewed for each criterion, so most criteria in a section share the same ones.</p>
</details>
<button type="reset">Clear all</button>
</form>
<div class="results">
<p id="count" role="status"></p>
<p id="none" class="note" hidden>No criteria match. Try fewer filters or a different word.</p>
{"".join(out)}
</div>
</div>"""


def levels_page(sections, criteria):
    rows = []
    for s in sections.values():
        for c in (criteria[i] for i in s["criteria"] if "level" in criteria[i]):
            v1 = esc(v1_label(c))
            cells = "".join(f"<td>{esc(c['review'][k])}</td>" for k, _, _ in REVIEW)
            rows.append(f'<tr><th scope="row"><a href="criterion-{c["id"]}.html">{esc(c["shortName"])}</a></th>'
                        f"<td>{v1}</td><td>{esc(c['level'])}</td>{cells}</tr>")
    heads = "".join(f'<th scope="col">{label}</th>' for _, label, _ in REVIEW)
    defs = "".join(f"<div><dt>{label}</dt><dd>{hint}</dd></div>" for _, label, hint in REVIEW)
    return f"""<h1>Levels compared</h1>
<p>Version 1.0 labels each section Requirement or Best Practice, and marks some statements ⭐ experimental. One idea under discussion replaces these with one level per criterion: Basic, Intermediate or Advanced, adapted from the <a href="https://gameaccessibilityguidelines.com/">Game Accessibility Guidelines</a>. Nothing has been decided.</p>
<p class="note">Every level and review value on this page is illustrative. They were drafted to show the layout and have not been reviewed by the group. Advanced is not meant to read as optional. Only the Audio Descriptions criteria have drafted levels so far.</p>
<div class="scroll" role="region" aria-labelledby="levels-caption" tabindex="0">
<table>
<caption id="levels-caption">Audio Descriptions criteria under both systems</caption>
<thead><tr><th scope="col">Criterion</th><th scope="col">Version 1.0 label</th><th scope="col">Proposed level</th>{heads}</tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
</div>
<h2>What the review inputs mean</h2>
<dl class="key">{defs}</dl>"""


def example_page(e, criteria, sections, refs, gloss):
    met = "".join(
        f'<li><a href="criterion-{c["id"]}.html">{esc(sections[c["section"]]["title"])}: {esc(c["shortName"])}</a></li>'
        for c in (criteria[i] for i in e["meets"]))
    return f"""<h1>{esc(e["title"])}</h1>
<p class="meta">{esc(e["group"])} · Publisher: {esc(e["publisher"])} · <a href="{esc(e["url"])}">{esc(e["title"])} website</a></p>
{paras(e["body"], gloss)}
<h2>Criteria it meets</h2>
<ul>{met}</ul>
<h2>Sources</h2>
<ul>{"".join(f"<li>{ref_link(refs, r)}</li>" for r in e["references"])}</ul>
{flags_html(e, gloss)}"""


def home_page(sections, criteria):
    rows = "".join(f'<li><a href="section-{s["id"]}.html">{" › ".join(map(esc, [*path_of(s), s["title"]]))}</a> ({len(s["criteria"])})</li>'
                   for s in sections.values())
    return f"""<h1>Guidelines prototype</h1>
<p>A throwaway prototype that builds {len(sections)} sections of the MSF XR Accessibility Guidelines as web pages. It exists to try out how people could browse and filter the criteria, and how pages link to each other. Nothing here is approved: IDs, short names, field names, levels and layout are all open.</p>
<p><a href="criteria.html"><strong>Browse and filter all {len(criteria)} criteria</strong></a></p>
<h2>What it tries out</h2>
<ul>
<li>Search and filters on one page, with a link you can share for any set of filters.</li>
<li>Glossary terms that show their meaning when you hover over them or reach them with the Tab key.</li>
<li>The criterion as the basic unit: each criterion has its own page, tags and references.</li>
<li>One level per criterion instead of version 1.0's labels, on Audio Descriptions only. See <a href="levels.html">Levels compared</a>.</li>
<li>Pages that link both ways: a criterion lists the examples that meet it, and <a href="example-cosmonious-high.html">an example</a> lists its criteria.</li>
</ul>
<h2>Sections</h2>
<p>The number of criteria is in brackets.</p>
<ul>{rows}</ul>
<h2>Where the content comes from</h2>
<p>Criterion statements, tags, references and the example text are copied from the accepted text of the <a href="https://docs.google.com/document/d/1wRHflVnJhRqZh6IvVAbWZGm0qXrkcJ2RxdRNaQjsMdY/edit?usp=sharing">working document</a> as it stood on 20 November 2026. Pending suggestions were left out. The working document remains the source of truth.</p>
<p>Most short names, and all levels, review values and open questions, were drafted with Claude. They have not been reviewed.</p>"""


def main():
    sections, criteria, examples = load_dir("sections"), load_dir("criteria"), load_dir("examples")
    refs, _ = parse_front(CONTENT / "references.md")
    errors = check(sections, criteria, examples, refs)
    if errors:
        print("Not built. Fix these first:", *errors, sep="\n  ")
        sys.exit(1)
    sections = dict(sorted(sections.items(), key=lambda kv: int(kv[1]["order"])))
    gloss = Glossary(json.loads(GLOSSARY.read_text(encoding="utf-8")))
    template = (HERE / "template.html").read_text(encoding="utf-8")
    pages = {"index.html": ("Home", home_page(sections, criteria)),
             "criteria.html": ("Criteria", criteria_page(sections, criteria, gloss)),
             "levels.html": ("Levels compared", levels_page(sections, criteria))}
    for s in sections.values():
        pages[f"section-{s['id']}.html"] = (s["title"], section_page(s, criteria, gloss))
    for c in criteria.values():
        s = sections[c["section"]]
        pages[f"criterion-{c['id']}.html"] = (f"{s['title']}: {c['shortName']}",
                                             criterion_page(c, s, criteria, examples, refs, gloss))
    for e in examples.values():
        pages[f"example-{e['id']}.html"] = (e["title"], example_page(e, criteria, sections, refs, gloss))
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.html"):
        if old.name not in pages:
            old.unlink()
    for name, (title, body) in pages.items():
        (OUT / name).write_text(page(template, gloss, title, body, name), encoding="utf-8")
    (OUT / "site.js").write_text((HERE / "site.js").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Built {len(pages)} pages in {OUT.relative_to(HERE)}/")


if __name__ == "__main__":
    main()
