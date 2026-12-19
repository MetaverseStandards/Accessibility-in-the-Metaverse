# Guidelines prototype: browsing and filtering

A throwaway prototype that builds ten sections (55 criteria) of the MSF XR Accessibility Guidelines as web pages. It
exists to try out how people could browse and filter the criteria, and how pages could link to each other. Nothing here
is approved: IDs, short names, field names, levels and layout are all open, and the working group may discard all of it.

Open `site/index.html` to see the pages, or `site/criteria.html` to go straight to the filters.

## What it tries out

- **Browsing and filtering.** `site/criteria.html` lists every criterion by topic and section. Search covers the short
  name, statement, section and topic. Choices in one filter group widen the results, and different groups narrow them.
  The address holds the current choices, so a filtered list can be shared, and tags on criterion pages link to one.
  Without scripts, the page lists everything.
- **Glossary tooltips.** Any term or alias in the [glossary prototype](../glossary/) becomes a link the first time it
  appears in a statement or paragraph. Hovering over it or reaching it with the Tab key shows a tooltip. Esc closes it.
  On a touch screen, tapping goes to the glossary entry.
- **The criterion as the basic unit.** Each ✅ statement has its own file and page, with its own tags and references.
- **One level per criterion**, on Audio Descriptions only. `site/levels.html` shows them next to the version 1.0 labels.
- **Links both ways.** A criterion lists the examples that meet it, and an example lists its criteria.
- **Markdown files with front matter**, built into plain HTML by a short Python script with no dependencies.

## Known limits

- **One tooltip has no definition.** "Head-mounted display" only says whose definition it uses. See the
  [glossary README](../glossary/README.md).
- **Quoted WCAG definitions are written for the web.** Some don't fit XR well. Their tooltips say that the glossary
  has a draft note, but don't show it.
- **Tag filters work by section, not by criterion.** The working document records tags once per section.
- **There is no level or platform filter.** Only three criteria have a drafted level, and these sections record no platform.
- **Glossary links add many Tab stops** to the criteria page, mostly for the word "application".

## Where the content comes from

- Criterion statements, Tags lines, references and the Cosmonious High text are copied from the accepted text of the
  working document as of the 20 November 2026 export. Pending suggestions are left out.
- Where the document starts a sentence once for a whole list ("The application:"), each statement repeats it.
- Reference lists keep only entries with a link. Subheadings and quoted WCAG text in them are left out, and so is the
  second link of one entry with two.
- Tags and references are copied from the section to each criterion and marked "not reviewed". Tags outside the usual
  access needs and responsibilities ("Identity", "Platform") appear on the section page but not in the filters.
- **Most short names, and all levels, review values and open questions, were drafted with Claude.** So were three of the
  matches between Cosmonious High and criteria. None have been reviewed, and the pages say so.

## Files

```
content/
  sections/*.md                      topic, subtopic, order, criteria in order
  criteria/*.md                      one file per criterion
  examples/cosmonious-high.md        an application and the criteria it meets
  references.md                      every reference once, by ID
template.html                        page layout
site.js                              tooltips, search and filters
build.py                             checks the content and writes site/
site/                                generated pages; don't edit by hand
```

## Change it

Edit a file in `content/`, then run:

```
python build.py
```

The build stops, writing nothing, if a criterion names a section or reference that doesn't exist, or uses a tag, label
or level outside the allowed lists.

Front matter uses a small part of YAML only: `key: value`, `key: [a, b]`, and a key followed by indented `- item` or
`sub: value` lines. Don't quote values. A references entry is `id: Title | https://address`.

Glossary terms are found automatically, from `../glossary/terms.json`. If a word isn't meant as the glossary term, such
as "a typical target is one to two lines", add the term's ID to the criterion: `notGlossary: [target]`.

## Checks run

On 18 December 2026:

- All 69 pages and the two glossary prototype pages, light mode, at 1280, 640 and 320px wide, and dark mode at 1280px:
  axe-core 4.14.1, reflow and text spacing. No problems were found.
- Tooltips: one per term on every page at each of those sizes. All opened and stayed inside the window. Hover, moving onto
  the tooltip, Esc and keyboard focus were tried by hand on one criterion page.
- Filters: each group, combined groups, search, no matches, clearing, and starting from a shared address.
- Keyboard: the criteria page only. All 178 Tab stops showed a visible outline, in a sensible order. This was before the
  WCAG credit added three links to the footer.
- Links: no broken ones found. Four outside pages (two on ACM, one each on IGN and Fandom) refuse automated checks and need
  opening by hand.
- Every criterion statement matches the working document export word for word.

Not tested: screen readers, real browser zoom, forced colors, touch, other browsers. There is no animation.
