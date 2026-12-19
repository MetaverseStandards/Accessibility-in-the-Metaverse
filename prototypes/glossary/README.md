# Glossary prototype

A small prototype to discuss how a glossary could work. Nothing here is approved: the terms, wording, field names,
and IDs are all open. If you delete it, also remove the links to it from the site home page (`index.html` in the top
folder).

## What it shows

- One data file (`terms.json`) that everything is built from.
- A permanent link for every term, such as `index.html#captions`. An old ID can be kept in `formerIds`, so links to it
  still work after a rename.
- Where each term stands against WCAG and the MSF Glossary: adopted, adopted with an XR note, differs, or ours.
- Criteria that link to terms by ID, and terms that list the criteria using them.
- A build that stops if a criterion links to a term that doesn't exist.

## What it leaves out

- **The definition of "head-mounted display".** The MSF Glossary takes it from an ISO report (ISO/TR 9241-380), so the
  entry links to it. Quoting it may need ISO's permission.
- **Notes and examples from quoted definitions.** Only the definition itself is quoted.
- **Most terms.** Only 18 are included.

## Quoted definitions

- 11 definitions are quoted word for word from WCAG 2.2, and one ("immersive") from the MSF Glossary.
- The [W3C Document License](https://www.w3.org/copyright/document-license-2023/) allows copying with a link to the
  document, its copyright notice and its status. The footer of every page gives these. Don't reword a quote, because the
  license doesn't allow changed versions.
- The MSF Glossary repository has no license file, and its "immersive" definition comes from the X3D standard
  (ISO/IEC 19775-1). Check both before publishing more MSF quotes.
- `python build.py --check-sources` stops if a quote no longer matches its source.

## Try it

Open `index.html`. To change the content, edit `terms.json` or `sample-criteria.json`, then run:

```
python build.py
```

Add `--check-sources` to also check that the WCAG and MSF links still work.
