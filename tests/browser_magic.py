#!/usr/bin/env python3
"""Browser test of the Marin Magic workflow, over HTTP with Playwright.

Loads small fixture files (never real records), checks that the generated HTML is right (sorted, escaped, blank
values skipped, heading level, field order and choice), that the Text and HTML tabs and the buttons work, and that
every button has an accessible name. Needs Playwright for Python with Chromium.  Run: python3 tests/browser_magic.py
"""
from __future__ import annotations

import datetime
import json
import sys
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from openpyxl import Workbook
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

CSV = (
    "Name,Email,Notes\n"
    "Bo,b@example.org,Second\n"
    "Ann,a@example.org,\n"
    ",nobody@example.org,Has no heading\n"
    "Cy,c@example.org,\"A <b>bold</b> & \"\"quoted\"\" note\"\n"
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def write(directory: Path, name: str, text: str) -> str:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def output(page) -> str:
    return page.evaluate("document.querySelector('#html-panel').textContent")


def bo(html: str) -> str:
    """Bo's record, the one that has both an email and a note."""
    return html.split("<h2>Bo</h2>")[1].split("<h2>")[0]


def state(page, step: str) -> str:
    return page.get_attribute(f"nav.steps a[href='#{step}']", "data-step-state")


def go(page, step: str):
    """Open a step from the steps column."""
    page.click(f"nav.steps a[href='#{step}']")
    page.wait_for_function(f"() => !document.getElementById('{step}').hidden")


def open_file(page, path: str):
    """Load a file: Upload is marked completed and the app moves on to Design."""
    page.set_input_files("#file-input", path)
    page.wait_for_function("() => !/Reading/.test(document.querySelector('#file-status').textContent) && document.querySelector('nav.steps a[href=\"#upload\"]').dataset.stepState === 'complete' && !document.getElementById('design').hidden && document.querySelector('#html-panel').textContent.length > 0")
    page.wait_for_timeout(100)


def run(browser, base, tmp: Path):
    context = browser.new_context(viewport={"width": 1100, "height": 900}, accept_downloads=True)
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))
    page = context.new_page()
    problems = []
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    sheet_js_requests = []
    page.on("request", lambda r: sheet_js_requests.append(r.url) if r.url.endswith("xlsx.full.min.js") else None)
    page.goto(base)
    page.wait_for_selector("#browse-files")
    require(not sheet_js_requests, "The spreadsheet reader is not loaded with the page")

    # Steps: Upload is current and nothing is completed. With no file, Design and Preview say to upload first,
    # link back to Upload, and show none of their controls.
    require([state(page, s) for s in ("upload", "design", "preview")] == ["current", "upcoming", "upcoming"], "Upload is the current step")
    require(page.title() == "Marin Magic: Upload (step 1 of 3)", f"The title names the step: {page.title()}")
    for step in ("design", "preview"):
        go(page, step)
        require(state(page, "upload") == "upcoming", "Looking ahead does not complete Upload")
        require(page.is_visible(f"#{step} .step-empty") and page.inner_text(f"#{step} .step-empty") == "Upload a file first", f"{step} says to upload first")
        require(page.is_hidden(f"#{step} .step-box"), f"{step} shows no controls before a file is loaded")
    page.click("#preview .step-empty a")
    page.wait_for_function("() => document.activeElement.id === 'upload-heading'")
    require(page.is_visible("#browse-files"), "The empty state's link opens Upload")

    # Load a CSV: the first column is the heading, the rest are choices.
    open_file(page, write(tmp, "people.csv", CSV))
    options = page.locator("#heading-column option").all_text_contents()
    require(options == ["Name", "Email", "Notes"], f"Heading choices are the column names: {options}")
    first = output(page)
    require(first.startswith("<h2>Ann</h2>"), f"Records are sorted by heading, ignoring case: {first[:60]}")
    require(first.index("<h2>Ann</h2>") < first.index("<h2>Bo</h2>") < first.index("<h2>Cy</h2>"), "Ann, Bo, Cy in order")
    require("nobody@example.org" not in first, "A row with no heading is left out")
    require("<li>Notes: Second</li>" in first, "A list item is 'Column: value'")
    require("<li>Notes: </li>" not in first and first.count("Notes:") == 2, "Blank values make no list item")
    require("<li>Email: a@example.org</li>" in first, "Chosen columns appear")

    # Escaping: HTML and ampersands in the data are text, not markup.
    require("&lt;b&gt;bold&lt;/b&gt; &amp; \"quoted\" note" in first or "&lt;b&gt;bold&lt;/b&gt; &amp; &quot;quoted&quot; note" in first,
            "Markup in the data is escaped")
    require(page.locator("#text-panel b").count() == 0, "No bold element is created from the data")
    require('<b>bold</b> & "quoted" note' in page.locator("#text-panel").inner_text(), "The preview shows the markup in the data as plain text")

    # The file moved the person to Design; Preview shows the result.
    require(state(page, "upload") == "complete" and state(page, "design") == "current", "Upload is completed and Design is current")
    require(page.is_hidden("#design .step-empty") and page.is_visible("#heading-column"), "Design shows its fields once a file is loaded")
    go(page, "preview")
    # The Text tab shows the result; the HTML tab shows the source.
    require(page.locator("#text-panel h2").first.inner_text() == "Ann", "The Text tab renders the headings")
    page.click("#html-tab")
    require(page.is_visible("#html-panel") and page.is_hidden("#text-panel"), "The HTML tab shows the source")
    require(page.get_attribute("#html-tab", "aria-selected") == "true" and page.get_attribute("#text-tab", "aria-selected") == "false", "Tab state")
    page.focus("#html-tab")
    page.keyboard.press("ArrowLeft")
    require(page.get_attribute("#text-tab", "aria-selected") == "true" and page.is_visible("#text-panel"), "Arrow keys move between tabs")

    def preview():
        go(page, "preview")
        page.click("#generate-preview")

    # Heading level.
    go(page, "design")
    page.select_option("#heading-level", "h3")
    preview()
    require(output(page).startswith("<h3>Ann</h3>") and "<h2>" not in output(page), "The heading level is used")
    go(page, "design")
    page.select_option("#heading-level", "h2")

    # Field choice and order.
    page.uncheck("#field-list input:checked >> nth=0") if page.locator("#field-list input:checked").count() == 2 else None
    preview()
    require("Email:" not in output(page) and "Notes: Second" in output(page), "Unchecking a field removes it")
    go(page, "design")
    page.check("#field-list li:has-text('Email') input, #field-list [class*=field-item]:has-text('Email') input")
    preview()
    before = bo(output(page))
    require(before.index("Email:") < before.index("Notes:"), "Fields follow the list order")
    go(page, "design")
    page.click("button[aria-label='Move Email down']")
    preview()
    after = bo(output(page))
    require(after.index("Notes:") < after.index("Email:"), "Move down changes the output order")
    go(page, "design")
    page.click("button[aria-label='Move Email up']")
    preview()
    require(bo(output(page)).index("Email:") < bo(output(page)).index("Notes:"), "Move up puts it back")

    # Download and reset.
    for button, name, check in (
        ("#result-actions .menu:has([data-marin-action=download]) [data-format=html]", "marinmagic-output.html", lambda t: "<h2>Ann</h2>" in t and "<script" not in t),
        ("#result-actions .menu:has([data-marin-action=download]) [data-format=text]", "marinmagic-output.txt", lambda t: t.startswith("Ann\nEmail: a@example.org") and "<" not in t.split("Cy")[0]),
        ("#result-actions .menu:has([data-marin-action=download]) [data-format=markdown]", "marinmagic-output.md", lambda t: t.startswith("## Ann\n\n- Email: a@example.org")),
    ):
        require(page.is_hidden("#result-actions .menu:has([data-marin-action=download]) .menu-panel"), "The Download menu starts closed")
        require(page.locator("#result-actions .menu:has([data-marin-action=download]) .menu-panel button").all_text_contents() == ["Text", "HTML", "Markdown"], "The Download menu lists Text, HTML and Markdown")
        page.click("#result-actions .menu:has([data-marin-action=download]) [data-marin-action=download]")
        with page.expect_download() as info:
            page.click(button)
        require(info.value.suggested_filename == name, f"The download is named {name}: {info.value.suggested_filename}")
        saved = Path(info.value.path()).read_text(encoding="utf-8")
        require(check(saved), f"{name} has the generated content: {saved!r}")
    # A change of mind: Reset clears the file and goes back to Upload, and Design and Preview wait again.
    page.click("#reset-tool")
    page.wait_for_function("() => document.activeElement.id === 'upload-heading'")
    require("Ann" not in output(page) and page.text_content("#file-status") == "File cleared.", "Reset clears the result")
    require([state(page, s) for s in ("upload", "design", "preview")] == ["current", "upcoming", "upcoming"], "Reset leaves no step completed")
    go(page, "preview")
    require(page.is_visible("#preview .step-empty") and page.is_hidden("#generate-preview"), "Preview waits for a file again after Reset")

    open_file(page, write(tmp, "people.csv", CSV))
    go(page, "preview")
    # The action buttons: the one main action with its words, then the shell's icon-only Copy and Download, then Reset, each named.
    order = page.evaluate("""() => [...document.querySelectorAll('.magic-actions > button, .magic-actions [data-marin-action]')].map((b) => [b.id || b.dataset.marinAction, b.getAttribute('aria-label') || b.textContent.trim(), b.textContent.trim(), b.hasAttribute('title')])""")
    require([o[0] for o in order] == ["generate-preview", "copy", "download", "reset-tool"], f"Action order: {order}")
    require(order[0][2] == "Get preview" and all(o[2] == "" and o[3] for o in order[1:]), f"Copy, Download and Reset are icon-only with a title: {order}")
    require([o[1] for o in order[1:]] == ["Copy the result, choose a format", "Download the result, choose a format", "Reset"], f"Action names: {order}")
    # Copy is one button with a menu of formats; choosing one runs it and closes the menu.
    require(page.is_hidden("#result-actions .menu:has([data-marin-action=copy]) .menu-panel"), "The Copy menu starts closed")
    page.click("#result-actions .menu:has([data-marin-action=copy]) [data-marin-action=copy]")
    names = page.locator("#result-actions .menu:has([data-marin-action=copy]) .menu-panel button").all_text_contents()
    require(names == ["Text", "HTML", "Markdown"], f"The Copy menu lists Text, HTML and Markdown, in the Download order: {names}")
    page.click("#result-actions .menu:has([data-marin-action=copy]) [data-format=html]")
    page.wait_for_function("() => document.querySelector('#result-actions .action-status').textContent === 'Copied the result as HTML.'")
    require(page.is_hidden("#result-actions .menu:has([data-marin-action=copy]) .menu-panel"), "Choosing a format closes the Copy menu")
    page.click("#result-actions .menu:has([data-marin-action=copy]) [data-marin-action=copy]")
    page.click("#result-actions .menu:has([data-marin-action=copy]) [data-format=text]")
    page.wait_for_function("() => document.querySelector('#result-actions .action-status').textContent === 'Copied the result as text.'")
    rich = page.evaluate("""async () => { const [item] = await navigator.clipboard.read(); return await (await item.getType('text/html')).text(); }""")
    require("style=" not in rich and "<strong" not in rich and rich.startswith("<h2>"), f"Rich text copy is plain HTML, with no styles or strong tags: {rich[:200]}")
    page.click("#result-actions .menu:has([data-marin-action=copy]) [data-marin-action=copy]")
    page.click("#result-actions .menu:has([data-marin-action=copy]) [data-format=markdown]")
    page.wait_for_function("() => document.querySelector('#result-actions .action-status').textContent === 'Copied the result as Markdown.'")
    require(page.evaluate("navigator.clipboard.readText()").startswith("## "), "Copy Markdown puts Markdown on the clipboard")

    # JSON input.
    open_file(page, write(tmp, "people.json", json.dumps([{"Name": "Dee", "Email": "d@example.org"}, {"Name": "Al", "Email": "al@example.org"}])))
    require(output(page).startswith("<h2>Al</h2>"), "JSON input works and is sorted")

    # Excel input: a formatted number (date, time, percent, money) reads as the spreadsheet shows it; an unformatted one stays whole.
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Name", "Value"])
    cells = [("Plain date", datetime.date(2026, 3, 5), "mm-dd-yy"), ("Long date", datetime.date(2026, 3, 5), "mmmm d, yyyy"),
             ("Time", datetime.time(14, 30), "h:mm AM/PM"), ("Number", 46086, "General"), ("Zero", 0, "General"),
             ("Percent", 0.25, "0%"), ("Money", 1234.5, '"$"#,##0.00'), ("Accounting", 1234.5, '_("$"* #,##0.00_);_("$"* \\(#,##0.00\\);_("$"* "-"??_);_(@_)'),
             ("Zip code", 415, "00000"), ("Long ID", 123456789012, "General")]
    for row, (name, value, number_format) in enumerate(cells, 2):
        sheet.append([name, value])
        sheet.cell(row, 2).number_format = number_format
    require(not sheet_js_requests, "CSV and JSON files do not load the spreadsheet reader")
    workbook.save(tmp / "dates.xlsx")
    open_file(page, str(tmp / "dates.xlsx"))
    html = output(page)
    for name, shown in (("Plain date", "3/5/2026"), ("Long date", "March 5, 2026"), ("Time", "2:30 PM"), ("Number", "46086"), ("Zero", "0"),
                        ("Percent", "25%"), ("Money", "$1,234.50"), ("Accounting", "$1,234.50"), ("Zip code", "00415"), ("Long ID", "123456789012")):
        require(f"<h2>{name}</h2><ul><li>Value: {shown}</li></ul>" in html, f"{name} reads as {shown}: {html}")

    # The older .xls format reads the same way. tests/fixtures/formats.xls holds invented values; openpyxl cannot write .xls.
    open_file(page, str(ROOT / "tests/fixtures/formats.xls"))
    html = output(page)
    for name, shown in (("Plain date", "3/5/2026"), ("Long date", "March 5, 2026"), ("Time", "2:30 PM"), ("Percent", "25%"),
                        ("Money", "$1,234.50"), ("Accounting", "$1,234.50"), ("Zip", "00415"), ("Long ID", "123456789012")):
        require(f"<h2>{name}</h2><ul><li>Value: {shown}</li>" in html, f".xls: {name} reads as {shown}: {html}")

    # Bad characters are fixed, not shown as errors: a Windows-1252 file (a curly apostrophe saved as one
    # byte), a UTF-8 file that already holds a replacement character, curly quotes, and a wrongly decoded apostrophe.
    legacy = tmp / "legacy.csv"
    legacy.write_bytes(b"Name,Note\nJimmy\x92s,Caf\xe9 \x93open\x94\n")
    open_file(page, str(legacy))
    html = output(page)
    require("<h2>Jimmy's</h2>" in html, f"A Windows-1252 apostrophe becomes a plain apostrophe: {html}")
    require("Caf\u00e9" in html and "&quot;open&quot;" in html, f"Accents are kept and curly quotes become plain: {html}")
    require(page.text_content("#file-status").strip() == "", "No message is shown about fixed characters")
    open_file(page, write(tmp, "broken.csv", "Name,Note\nJimmy\ufffds,It\u2019s \u00e2\u20ac\u2122fine\u2026\n"))
    html = output(page)
    require("<h2>Jimmy's</h2>" in html and "It's 'fine..." in html, f"A replacement character, curly apostrophes and mis-decoded text are fixed: {html}")
    require("\ufffd" not in html, "No replacement characters are left")

    # A file with no usable rows leaves nothing from the earlier file to copy: Upload is no longer completed.
    page.set_input_files("#file-input", write(tmp, "headers-only.csv", "Name,Email\n"))
    page.wait_for_function("() => document.querySelector('#file-status').textContent.includes('No usable data')")
    require(state(page, "upload") != "complete" and output(page) == "", "A file with no rows clears the result and Upload")
    go(page, "preview")
    require(page.is_visible("#preview .step-empty"), "Preview waits for a usable file")

    # The reader was fetched once, for the Excel file above and no other, and a file it cannot read is said so.
    require(len(sheet_js_requests) == 1, f"The Excel file loaded the reader once: {sheet_js_requests}")
    # If the reader cannot be fetched, an Excel file says so instead of failing silently, and the page keeps working.
    # Its own context with the offline worker off: in the main context the worker would answer with its saved copy.
    no_reader = browser.new_context(viewport={"width": 1100, "height": 900}, service_workers="block")
    offline = no_reader.new_page()
    offline.route("**/xlsx.full.min.js", lambda route: route.abort())
    offline.goto(base)
    offline.wait_for_selector("#browse-files")
    offline.set_input_files("#file-input", str(tmp / "dates.xlsx"))
    offline.wait_for_function("() => document.querySelector('#file-status').textContent.includes('Could not read the spreadsheet')")
    no_reader.close()

    # Unsupported file types are refused with a message.
    page.set_input_files("#file-input", write(tmp, "notes.txt", "hello"))
    page.wait_for_function("() => document.querySelector('#file-status').textContent.includes('Unsupported')")

    # Every button has a name; icon-only buttons also have a tooltip.
    unnamed = page.evaluate("""() => [...document.querySelectorAll('button, [role=button]')].filter(b => !(b.getAttribute('aria-label') || b.textContent || '').trim()).map(b => b.outerHTML.slice(0, 80))""")
    require(not unnamed, f"Every button has a name: {unnamed}")
    icon_only = page.evaluate("""() => [...document.querySelectorAll('button.action-button')].filter(b => !(b.textContent || '').trim() && !b.title).map(b => b.id)""")
    require(not icon_only, f"Icon-only buttons have a tooltip: {icon_only}")
    # The page is never wider than the window, desktop or phone.
    require(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "No horizontal scroll at 1100 px")
    page.set_viewport_size({"width": 390, "height": 800})
    page.wait_for_timeout(200)
    require(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "No horizontal scroll at 390 px")
    require(not problems, f"Console or page errors: {problems}")
    context.close()


def main():
    handler = partial(Handler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            run(browser, base, Path(temp))
        finally:
            browser.close()
            server.shutdown()
    print("Marin Magic browser workflow: PASS")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
