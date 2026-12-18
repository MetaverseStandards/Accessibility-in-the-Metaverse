# Guidelines prototype: Audio Descriptions

A throwaway prototype that builds one section of the MSF XR Accessibility Guidelines as web pages. It exists to try
out how the content could be stored and how pages could link to each other. Nothing here is approved: IDs, field
names, levels and layout are all open, and the working group may discard all of it.

Open `site/index.html` to see the pages.

## What it tries out

- **The criterion as the basic unit.** Each ✅ statement has its own file and page, with its own level, tags and
  references.
- **One level per criterion.** Basic, Intermediate or Advanced, with the review inputs behind it (reach, impact, cost,
  implemented, testable). `site/levels.html` shows them next to the version 1.0 labels.
- **Links both ways.** A criterion lists the examples that meet it, an example lists its criteria, and criteria link
  to terms in the [glossary prototype](../glossary/).
- **Markdown files with front matter**, built into plain HTML by a short Python script with no dependencies.

## Where the content comes from

- Criterion statements, the section's Tags line, references and the Cosmonious High text are copied from the accepted
  text of the working document as of the 20 November 2026 export. Pending suggestions are left out.
- The working document's tags and references are recorded once per section. Here they are copied to each criterion
  and marked "not reviewed".
- **Levels, review values and open questions were drafted with Claude** to show the layout. They have not been
  reviewed, and every page says so.

## Files

```
content/
  sections/audio-descriptions.md     section: topic, subtopic, criteria in order
  criteria/*.md                      one file per criterion
  examples/cosmonious-high.md        an application and the criteria it meets
  references.md                      every reference once, by ID
template.html                        page layout
build.py                             checks the content and writes site/
site/                                generated pages; don't edit by hand
```

## Change it

Edit a file in `content/`, then run:

```
python build.py
```

The build stops, writing nothing, if a criterion names a section, reference or glossary term that doesn't exist, or
uses a level outside Basic, Intermediate and Advanced.

Front matter uses a small part of YAML only: `key: value`, `key: [a, b]`, and a key followed by indented `- item` or
`sub: value` lines. Don't quote values. A references entry is `id: Title | https://address`. Inside a statement,
`[words](glossary:term-id)` links to a glossary term.

## Checks run

On 18 December 2026, on all seven pages: axe-core 4.14.1 in light and dark modes, link check, heading order, reflow
at 320px and 640px wide, text spacing, and keyboard focus order on one criterion page. No problems were found. One
outside link (ACM Digital Library) refuses automated checks and needs checking by hand.

Not tested: screen readers, real browser zoom, forced colors, touch, other browsers. The pages have no scripts or
animation.
