# Marin Magic

Turn spreadsheet data into web page text

Convert spreadsheet data into structured rich text for your content management system (CMS).

Marin Magic is a browser-based utility that:

* uploads CSV, XLSX, or JSON files
* converts rows into structured HTML
* previews rendered content and raw HTML
* supports rich text copy/paste into CMS editors
* allows drag-and-drop field ordering
* includes in-app Help and Updates tabs

---

# Features

## File support

* `.csv`
* `.xlsx`
* `.json`

## Excel formats

Excel stores dates, percents and money as numbers with a format. Magic uses the text the spreadsheet shows, such as `3/5/2026`, `25%` or `$1,234.50`. A cell with no format keeps its stored number.

## Odd characters

The shell's `marinReadText` reads CSV and JSON files (UTF-8 first, then Windows-1252) and `marinCleanText` cleans every value; Magic does not carry its own copy of either. A CSV or JSON file that is not UTF-8 (for example, saved from Excel) is read as Windows-1252, so a curly apostrophe stays an apostrophe instead of showing as a replacement character. Curly quotes become plain quotes, a replacement character between letters becomes an apostrophe, mis-decoded text such as `â€™` is repaired, and non-breaking spaces and invisible characters are normalized.

## Structured output

Generate:

* `h2`–`h6` headings
* unordered lists (`ul` / `li`)
* clean CMS-ready HTML

## Preview modes

### Text preview

Rendered rich text preview for CMS copy/paste.

### HTML preview

Raw HTML output for source/code editing.

## Copy and download

Copy and Download are each one button with a menu of formats, in the same order: Text, HTML, Markdown. Copy Text copies rich text for pasting into a visual editor; Download Text saves plain text.

### Copy rich text

Copies the generated HTML as rich text for visual CMS editors. It carries no styles, so the CMS applies its own heading and list formatting (no `<strong>` or inline fonts).

### Copy Markdown

Copies the output as Markdown: a heading at the chosen level and a `- Label: value` list for each record.

### Copy HTML source

Copies exact HTML markup.

## Field mapping

* choose heading column
* choose heading level
* select included fields
* drag/drop reorder list items

## GitHub updates tab

Lists the merged pull requests, newest first, 10 at a time up to 100, from:

[https://github.com/marincountygov/marin-magic](https://github.com/marincountygov/marin-magic)

Includes:

* pull request title, linked to it
* list of updates
* merge date and time

## Accessibility improvements

Includes:

* improved color contrast
* larger touch targets
* keyboard focus styles
* ARIA tab semantics
* reduced motion support
* operating-system light/dark preference without a manual toggle
* a feedback link in the footer

---

# How it works

## Example input

| Name               | Address              | Phone        |
| ------------------ | -------------------- | ------------ |
| Marin Civic Center | 3501 Civic Center Dr | 415-555-1234 |

## Example output

```html
<h2>Marin Civic Center</h2>
<ul>
  <li>Address: 3501 Civic Center Dr</li>
  <li>Phone: 415-555-1234</li>
</ul>
```

---

# Usage

## 1. Prepare your spreadsheet

* remove formulas
* use plain text values
* ensure headers are labeled clearly
* export/save as CSV if needed

## 2. Upload file

Supported formats:

* CSV
* XLSX
* JSON

## 3. Configure field mapping

### Select heading column

Used as the generated heading.

### Select heading level

Choose:

* h2
* h3
* h4
* h5
* h6

### Select columns for list

Choose which columns appear as list items.

### Reorder list items

Drag/drop rows to change output order.

## 4. Get preview

Click:

`Get preview`

## 5. Copy output

### Visual CMS editor

Use:

`Copy rich text`

### Source/code editor

Use:

`Copy HTML source`

---

# Tabs

## Home

Main conversion tool.

## Help

Displays workflow instructions for CMS publishing.

## Updates

Loads merged pull requests from the GitHub API.

---

# Technical notes

## Frontend stack

* HTML
* Marin App Shell (`vendor/marinos/`)
* Vanilla JavaScript
* locally vendored SheetJS (`xlsx`)
* locally vendored Jost font with system fallbacks

## MarinOS integration

Marin Magic vendors Marin App Shell under `vendor/marinos/`, with the pinned shell version recorded in `marin.yml`.

The shell owns common MarinOS application chrome (banner, header, info sections, footer, feedback), while application-specific logic remains in the app's own files.

**Do not edit vendored shell files under `vendor/marinos/` directly.**

---

# Updates data

The Updates tab reads this file, which marin-data saves from GitHub every day, so no visitor's browser calls GitHub:

```text
https://marincountygov.github.io/marin-data/data/updates/marin-magic.json
```

---

# CMS notes

Some CMS editors sanitize pasted HTML.

Recommended workflow:

## Visual editor

Use:

* Copy rich text

## Source/code editor

Use:

* Copy HTML source

---

# Accessibility

Marin Magic includes:

* WCAG-conscious contrast
* keyboard focus indicators
* large touch targets
* semantic tab roles
* reduced motion support

---

# Security

Marin Magic follows the [MarinOS security standard](https://github.com/marincountygov/marin-digital-standards/blob/main/security/standard.md). See [`SECURITY.md`](SECURITY.md) to report an issue, or the app's own `#security` section for a plain-language summary.

---

# Testing with WAVE

Prefer testing a locally served HTTP URL such as `http://localhost:8000/` (`python3 -m http.server 8000`) instead of opening the page with `file://`. Firefox extensions, including WAVE, generally cannot evaluate `file://` pages unless "Allow access to file URLs" is enabled for the extension in `about:addons`. A page that stays gray after WAVE is selected usually means the extension could not evaluate the local page, not that the site added an overlay.

---

# License

MIT — see [LICENSE](LICENSE).

## Home screen

The app can be added to a phone's, tablet's or computer's home screen, where it opens in its own window. After one visit with a connection, it also opens offline. It comes from the shared App Shell (`pwa:` in `marin.yml`).
