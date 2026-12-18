"""Build the Audio Descriptions prototype from the Markdown files in content/.

    python build.py    check the content, then write the pages to site/

Stops without writing anything if a check fails. Uses only the Python standard library.
Front matter is a small subset of YAML; see README.md.
"""
import html
import json
import re
import sys
from pathlib import Path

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
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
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

def check(sections, criteria, examples, refs, terms):
    errors = []
    req_crit = ["id", "shortName", "section", "statement", "v1Conformance", "v1Experimental", "level", "review",
                "accessNeed", "platform", "responsibility", "references"]
    for c in criteria.values():
        f = c["file"]
        errors += [f"{f}: missing {k}" for k in req_crit if k not in c]
        if c.get("section") not in sections:
            errors.append(f"{f}: unknown section {c.get('section')!r}")
        elif c["id"] not in sections[c["section"]]["criteria"]:
            errors.append(f"{f}: not listed in its section's criteria")
        if c.get("level") not in LEVELS:
            errors.append(f"{f}: level must be one of {', '.join(LEVELS)}")
        if c.get("v1Conformance") not in V1_CONFORMANCE:
            errors.append(f"{f}: v1Conformance must be one of {', '.join(V1_CONFORMANCE)}")
        if c.get("v1Experimental") not in ("yes", "no"):
            errors.append(f"{f}: v1Experimental must be yes or no")
        if set(c.get("review", {})) != {k for k, _, _ in REVIEW}:
            errors.append(f"{f}: review needs exactly {', '.join(k for k, _, _ in REVIEW)}")
        for target in [t for _, t in LINK.findall(c.get("statement", "") + "\n" + c.get("body", ""))]:
            if target.startswith("glossary:") and target[9:] not in terms:
                errors.append(f"{f}: no glossary term {target[9:]!r}")
    for s in sections.values():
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

def inline(text, terms):
    """Escape text and turn [label](url) and [label](glossary:id) into links."""
    out, pos = [], 0
    for m in LINK.finditer(text):
        out.append(esc(text[pos:m.start()]))
        label, target = m.groups()
        if target.startswith("glossary:"):
            tid = target[9:]
            out.append(f'<a class="term" href="{GLOSSARY_PAGE}#{esc(tid)}">{esc(label)}</a>')
        else:
            out.append(f'<a href="{esc(target)}">{esc(label)}</a>')
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def paras(body, terms):
    return "\n".join(f"<p>{inline(p.strip(), terms)}</p>" for p in re.split(r"\n\s*\n", body) if p.strip())


def plain(text):
    return LINK.sub(r"\1", text)


def ref_link(refs, rid):
    title, url = refs[rid].rsplit(" | ", 1)
    return f'<a href="{esc(url)}">{esc(title)}</a>'


def flags_html(item, terms):
    if not item.get("flags"):
        return ""
    lis = "".join(f"<li>{inline(x, terms)}</li>" for x in item["flags"])
    return f'<div class="note"><h2 class="small">Open questions</h2><ul>{lis}</ul></div>'


def page(template, title, body, nav_current):
    nav = [("index.html", "Prototype home"), ("section-audio-descriptions.html", "Audio Descriptions"),
           ("levels.html", "Levels compared"), ("example-cosmonious-high.html", "Example: Cosmonious High")]
    lis = "".join(
        f'<li><a href="{h}" aria-current="page">{t}</a></li>' if h == nav_current else f'<li><a href="{h}">{t}</a></li>'
        for h, t in nav)
    return (template.replace("{{title}}", esc(title) + " – Guidelines prototype")
            .replace("{{nav}}", f'<nav aria-label="Prototype"><ul class="nav" role="list">{lis}</ul></nav>')
            .replace("{{body}}", body))


def breadcrumb(section, last=None):
    parts = [esc(section["topic"]), esc(section["subtopic"])]
    if last:
        parts += [f'<a href="section-{section["id"]}.html">{esc(section["title"])}</a>', f'<span aria-current="page">{esc(last)}</span>']
    else:
        parts.append(f'<span aria-current="page">{esc(section["title"])}</span>')
    return '<nav aria-label="Breadcrumb"><ol class="crumbs">' + "".join(f"<li>{p}</li>" for p in parts) + "</ol></nav>"


def tags_dl(c):
    rows = [("Access need", c["accessNeed"]), ("Platform", c["platform"]), ("Responsibility", c["responsibility"])]
    return "".join(f"<div><dt>{k}</dt><dd>{esc(', '.join(v)) if v else 'Not recorded'}</dd></div>" for k, v in rows)


def criterion_page(c, section, criteria, examples, refs, terms):
    order = section["criteria"]
    i = order.index(c["id"])
    review = "".join(f"<tr><th scope=\"row\">{label}<span class=\"hint\">{hint}</span></th><td>{esc(c['review'][k])}</td></tr>"
                     for k, label, hint in REVIEW)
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
    v1 = esc(c["v1Conformance"]) + ("; marked ⭐ experimental" if c["v1Experimental"] == "yes" else "")
    return f"""{breadcrumb(section, c["shortName"])}
<h1>{esc(section["title"])}: {esc(c["shortName"])}</h1>
<p class="meta">Criterion ID: <code>{esc(c["id"])}</code> (prototype only)</p>
<blockquote class="statement"><p>{inline(c["statement"], terms)}</p></blockquote>
{paras(c["body"], terms)}
<h2>Level <span class="flag">illustrative, not reviewed</span></h2>
<p class="level">{esc(c["level"])}</p>
<table>
<caption>Review inputs behind the level (illustrative, not reviewed)</caption>
<thead><tr><th scope="col">Input</th><th scope="col">Value</th></tr></thead>
<tbody>{review}</tbody>
</table>
<p>Version 1.0 label: {v1}. <a href="levels.html">Compare the two systems</a>.</p>
<h2>Tags <span class="flag">copied from the section, not reviewed</span></h2>
<dl class="key">{tags_dl(c)}</dl>
<h2>References <span class="flag">copied from the section, not reviewed</span></h2>
<ul>{"".join(f"<li>{ref_link(refs, r)}</li>" for r in c["references"])}</ul>
<h2>Examples that meet this criterion</h2>
{ex}
{flags_html(c, terms)}
<h2>Feedback</h2>
<p><a href="https://docs.google.com/forms/d/e/1FAIpQLScDzfwDg7QkALQpBUcLN0_e98N1JuW69kF8vFD1XDPMyIB57w/viewform">Send feedback on this criterion</a> through the group's feedback form. Please name the criterion ID.</p>
<nav aria-label="Criteria in this section"><ul class="pager" role="list">{"".join(pager)}</ul></nav>"""


def section_page(s, criteria, terms):
    items = "".join(
        f'<li><a href="criterion-{c["id"]}.html">{esc(c["shortName"])}</a>: {esc(plain(c["statement"]))} '
        f'<span class="meta">Level: {esc(c["level"])} (illustrative)</span></li>'
        for c in (criteria[i] for i in s["criteria"]))
    return f"""{breadcrumb(s)}
<h1>{esc(s["title"])}</h1>
{paras(s["body"], terms)}
<h2>Criteria</h2>
<ol class="crit">{items}</ol>
<h2>As recorded in the working document</h2>
<p>Tags line for the whole section: {esc(s["sectionTags"])}</p>
{flags_html(s, terms)}"""


def levels_page(sections, criteria):
    rows = []
    for s in sections.values():
        for c in (criteria[i] for i in s["criteria"]):
            v1 = esc(c["v1Conformance"]) + (" ⭐" if c["v1Experimental"] == "yes" else "")
            cells = "".join(f"<td>{esc(c['review'][k])}</td>" for k, _, _ in REVIEW)
            rows.append(f'<tr><th scope="row"><a href="criterion-{c["id"]}.html">{esc(c["shortName"])}</a></th>'
                        f"<td>{v1}</td><td>{esc(c['level'])}</td>{cells}</tr>")
    heads = "".join(f'<th scope="col">{label}</th>' for _, label, _ in REVIEW)
    defs = "".join(f"<div><dt>{label}</dt><dd>{hint}</dd></div>" for _, label, hint in REVIEW)
    return f"""<h1>Levels compared</h1>
<p>Version 1.0 labels each section Requirement or Best Practice, and marks some statements ⭐ experimental. One idea under discussion replaces these with one level per criterion: Basic, Intermediate or Advanced, adapted from the <a href="https://gameaccessibilityguidelines.com/">Game Accessibility Guidelines</a>. Nothing has been decided.</p>
<p class="note">Every level and review value on this page is illustrative. They were drafted to show the layout and have not been reviewed by the group. Advanced is not meant to read as optional.</p>
<div class="scroll" role="region" aria-labelledby="levels-caption" tabindex="0">
<table>
<caption id="levels-caption">Audio Descriptions criteria under both systems</caption>
<thead><tr><th scope="col">Criterion</th><th scope="col">Version 1.0 label</th><th scope="col">Proposed level</th>{heads}</tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
</div>
<h2>What the review inputs mean</h2>
<dl class="key">{defs}</dl>"""


def example_page(e, criteria, sections, refs, terms):
    met = "".join(
        f'<li><a href="criterion-{c["id"]}.html">{esc(sections[c["section"]]["title"])}: {esc(c["shortName"])}</a></li>'
        for c in (criteria[i] for i in e["meets"]))
    return f"""<h1>{esc(e["title"])}</h1>
<p class="meta">{esc(e["group"])} · Publisher: {esc(e["publisher"])} · <a href="{esc(e["url"])}">{esc(e["title"])} website</a></p>
{paras(e["body"], terms)}
<h2>Criteria it meets</h2>
<ul>{met}</ul>
<h2>Sources</h2>
<ul>{"".join(f"<li>{ref_link(refs, r)}</li>" for r in e["references"])}</ul>
{flags_html(e, terms)}"""


def home_page(sections, criteria, examples):
    s = sections["audio-descriptions"]
    crit = "".join(f'<li><a href="criterion-{i}.html">{esc(criteria[i]["shortName"])}</a></li>' for i in s["criteria"])
    return f"""<h1>Guidelines prototype: Audio Descriptions</h1>
<p>A throwaway prototype that builds one section of the MSF XR Accessibility Guidelines as web pages. It exists to try out how the content is stored and how pages link to each other. Nothing here is approved: IDs, field names, levels and layout are all open.</p>
<h2>What it tries out</h2>
<ul>
<li>The criterion as the basic unit: each criterion has its own page, level, tags and references.</li>
<li>One level per criterion instead of version 1.0's labels. See <a href="levels.html">Levels compared</a>.</li>
<li>Pages that link both ways: a criterion lists the examples that meet it, and an example lists its criteria.</li>
<li>Links from criteria to terms in the <a href="{GLOSSARY_PAGE}">glossary prototype</a>.</li>
<li>Content stored as Markdown files, one per criterion, built into pages by a short Python script.</li>
</ul>
<h2>Pages</h2>
<ul>
<li><a href="section-audio-descriptions.html">{esc(s["topic"])} › {esc(s["subtopic"])} › {esc(s["title"])}</a>
<ul>{crit}</ul></li>
<li><a href="levels.html">Levels compared</a></li>
<li><a href="example-cosmonious-high.html">Example: Cosmonious High</a></li>
</ul>
<h2>Where the content comes from</h2>
<p>Criterion statements, tags, references and the example text are copied from the accepted text of the <a href="https://docs.google.com/document/d/1wRHflVnJhRqZh6IvVAbWZGm0qXrkcJ2RxdRNaQjsMdY/edit?usp=sharing">working document</a> as it stood on 20 November 2026. Pending suggestions were left out. The working document remains the source of truth.</p>
<p>Levels, review values and open questions were drafted with Claude to show the layout. They have not been reviewed.</p>"""


def main():
    sections, criteria, examples = load_dir("sections"), load_dir("criteria"), load_dir("examples")
    refs, _ = parse_front(CONTENT / "references.md")
    terms = {t["id"] for t in json.loads(GLOSSARY.read_text(encoding="utf-8"))["terms"]}
    errors = check(sections, criteria, examples, refs, terms)
    if errors:
        print("Not built. Fix these first:", *errors, sep="\n  ")
        sys.exit(1)
    template = (HERE / "template.html").read_text(encoding="utf-8")
    pages = {"index.html": ("Home", home_page(sections, criteria, examples)),
             "levels.html": ("Levels compared", levels_page(sections, criteria))}
    for s in sections.values():
        pages[f"section-{s['id']}.html"] = (s["title"], section_page(s, criteria, terms))
    for c in criteria.values():
        s = sections[c["section"]]
        pages[f"criterion-{c['id']}.html"] = (f"{s['title']}: {c['shortName']}",
                                             criterion_page(c, s, criteria, examples, refs, terms))
    for e in examples.values():
        pages[f"example-{e['id']}.html"] = (e["title"], example_page(e, criteria, sections, refs, terms))
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.html"):
        if old.name not in pages:
            old.unlink()
    for name, (title, body) in pages.items():
        (OUT / name).write_text(page(template, title, body, name), encoding="utf-8")
    print(f"Built {len(pages)} pages in {OUT.relative_to(HERE)}/")


if __name__ == "__main__":
    main()
