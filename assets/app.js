const fileInput = document.querySelector("#file-input");
const browseFilesButton = document.querySelector("#browse-files");
const fileStatus = document.querySelector("#file-status");
const headingColumn = document.querySelector("#heading-column");
const headingLevel = document.querySelector("#heading-level");
const fieldList = document.querySelector("#field-list");
const textPanel = document.querySelector("#text-panel");
const htmlPanel = document.querySelector("#html-panel");
const generatePreviewButton = document.querySelector("#generate-preview");
const downloadHtmlButton = document.querySelector("#download-html");
const resetToolButton = document.querySelector("#reset-tool");
const copyRichTextButton = document.querySelector("#copy-rich-text");
const copyHtmlButton = document.querySelector("#copy-html");
const previewTabs = Array.from(document.querySelectorAll("#text-tab, #html-tab"));

let headers = [];
let rows = [];
let output = "";
let outputText = "";
let outputMarkdown = "";
// The shell runs the steps; the app says when Upload is completed. Design and Preview need it (data-step-needs).
let steps = null;

function clean(value) {
  return value == null ? "" : String(value).trim();
}

function esc(value) {
  return clean(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showPreviewMessage(message) {
  const note = document.createElement("p");
  note.className = "app-help-text";
  note.textContent = message;
  textPanel.replaceChildren(note);
}

function setFileStatus(message) {
  fileStatus.textContent = message;
}

function activateTabs(tabs, activeTab) {
  tabs.forEach((tab) => {
    const selected = tab === activeTab;
    const panel = document.querySelector(`#${tab.getAttribute("aria-controls")}`);
    tab.setAttribute("aria-selected", selected ? "true" : "false");
    tab.tabIndex = selected ? 0 : -1;
    if (panel) panel.hidden = !selected;
  });
}

function setupTabs(tabs, onActivate) {
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      activateTabs(tabs, tab);
      onActivate(tab);
    });
    tab.addEventListener("keydown", (event) => {
      let nextIndex = index;
      if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
      else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
      else if (event.key === "Home") nextIndex = 0;
      else if (event.key === "End") nextIndex = tabs.length - 1;
      else return;
      event.preventDefault();
      tabs[nextIndex].focus();
      activateTabs(tabs, tabs[nextIndex]);
      onActivate(tabs[nextIndex]);
    });
  });
}

function parseCsv(text) {
  const out = [];
  let row = [];
  let cell = "";
  let inQuotes = false;
  const normalized = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  for (let i = 0; i < normalized.length; i += 1) {
    const ch = normalized[i];
    const next = normalized[i + 1];
    if (ch === "\"") {
      if (inQuotes && next === "\"") {
        cell += "\"";
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      row.push(cell);
      cell = "";
    } else if (ch === "\n" && !inQuotes) {
      row.push(cell);
      out.push(row);
      row = [];
      cell = "";
    } else {
      cell += ch;
    }
  }
  if (cell !== "" || row.length) {
    row.push(cell);
    out.push(row);
  }
  return out.filter((item) => Array.isArray(item) && item.some((value) => clean(value)));
}

function parseJson(text) {
  const data = JSON.parse(text);
  if (!Array.isArray(data)) throw new Error("JSON must be an array of objects.");
  const keys = [...new Set(data.flatMap((item) => Object.keys(item || {})))];
  return [keys, ...data.map((item) => keys.map((key) => (item && item[key] != null ? String(item[key]) : "")))];
}

function detectFileType(file) {
  const name = clean(file?.name).toLowerCase();
  const type = clean(file?.type).toLowerCase();
  if (name.endsWith(".xlsx") || name.endsWith(".xls")) return "xlsx";
  if (name.endsWith(".csv")) return "csv";
  if (name.endsWith(".json")) return "json";
  if (type.includes("spreadsheetml") || type.includes("ms-excel")) return "xlsx";
  if (type.includes("csv")) return "csv";
  if (type.includes("json")) return "json";
  return "unknown";
}

function moveItem(item, direction) {
  const sibling = direction < 0 ? item.previousElementSibling : item.nextElementSibling;
  if (!sibling) return;
  if (direction < 0) fieldList.insertBefore(item, sibling);
  else fieldList.insertBefore(sibling, item);
  setFileStatus(`Moved ${item.querySelector(".magic-field-label").textContent}.`);
}

function enableDragDrop() {
  let dragged = null;
  Array.from(fieldList.querySelectorAll(".magic-field-item")).forEach((item) => {
    item.addEventListener("dragstart", () => {
      dragged = item;
      item.classList.add("is-dragging");
    });
    item.addEventListener("dragend", () => {
      item.classList.remove("is-dragging");
      Array.from(fieldList.children).forEach((child) => child.classList.remove("is-drag-over"));
      dragged = null;
    });
    item.addEventListener("dragover", (event) => {
      event.preventDefault();
      if (dragged && dragged !== item) item.classList.add("is-drag-over");
    });
    item.addEventListener("dragleave", () => item.classList.remove("is-drag-over"));
    item.addEventListener("drop", (event) => {
      event.preventDefault();
      item.classList.remove("is-drag-over");
      if (!dragged || dragged === item) return;
      const items = Array.from(fieldList.children);
      if (items.indexOf(dragged) < items.indexOf(item)) fieldList.insertBefore(dragged, item.nextSibling);
      else fieldList.insertBefore(dragged, item);
    });
  });
}

function renderMapping() {
  headingColumn.innerHTML = "";
  fieldList.innerHTML = "";
  headers.forEach((header, index) => {
    const label = clean(header) || `Column ${index + 1}`;
    const option = document.createElement("option");
    option.value = String(index);
    option.textContent = label;
    headingColumn.appendChild(option);

    const item = document.createElement("div");
    item.className = "magic-field-item";
    item.draggable = true;
    const checkbox = document.createElement("input");
    checkbox.id = `field-${index}`;
    checkbox.type = "checkbox";
    checkbox.value = String(index);
    checkbox.checked = index !== 0;
    const checkboxLabel = document.createElement("label");
    checkboxLabel.className = "magic-field-label";
    checkboxLabel.setAttribute("for", checkbox.id);
    checkboxLabel.textContent = label;
    const controls = document.createElement("span");
    controls.className = "magic-move-controls action-group action-group--spaced";
    controls.setAttribute("role", "group");
    controls.setAttribute("aria-label", `Move ${label}`);
    const up = document.createElement("button");
    up.type = "button";
    up.className = "action-button";
    up.dataset.icon = "arrow-up";
    up.title = "Move up";
    up.setAttribute("aria-label", `Move ${label} up`);
    up.addEventListener("click", () => moveItem(item, -1));
    const down = document.createElement("button");
    down.type = "button";
    down.className = "action-button";
    down.dataset.icon = "arrow-down";
    down.title = "Move down";
    down.setAttribute("aria-label", `Move ${label} down`);
    down.addEventListener("click", () => moveItem(item, 1));
    controls.append(up, down);
    item.append(checkbox, checkboxLabel, controls);
    fieldList.appendChild(item);
  });
  enableDragDrop();
}

function buildOutput() {
  const headingIndex = Number(headingColumn.value);
  if (Number.isNaN(headingIndex)) throw new Error("No heading selected.");
  const tag = /^h[1-6]$/.test(headingLevel.value) ? headingLevel.value : "h2";
  const selectedColumns = Array.from(fieldList.querySelectorAll("input:checked"))
    .map((input) => Number(input.value))
    .filter((index) => index !== headingIndex);
  const records = rows
    .map((row) => ({ heading: clean(row[headingIndex]), row }))
    .filter((record) => record.heading)
    .sort((a, b) => a.heading.localeCompare(b.heading, undefined, { sensitivity: "base" }));
  const hashes = "#".repeat(Number(tag.slice(1)) || 2);
  const fields = (record) => selectedColumns.filter((index) => clean(record.row[index]));
  outputText = records.map((record) => [record.heading, ...fields(record).map((index) => `${headers[index]}: ${record.row[index]}`)].join("\n")).join("\n\n");
  outputMarkdown = records.map((record) => [`${hashes} ${record.heading}`, "", ...fields(record).map((index) => `- ${headers[index]}: ${record.row[index]}`)].join("\n")).join("\n\n");
  output = records.map((record) => {
    const listItems = selectedColumns
      .map((index) => clean(record.row[index]) ? `<li>${esc(headers[index])}: ${esc(record.row[index])}</li>` : "")
      .join("");
    return `<${tag}>${esc(record.heading)}</${tag}><ul>${listItems}</ul>`;
  }).join("");
  // The preview is built from elements, so a value from the file is only ever text. `output` is the HTML to copy.
  const preview = records.flatMap((record) => {
    const heading = document.createElement(tag);
    heading.textContent = record.heading;
    const list = document.createElement("ul");
    selectedColumns.filter((index) => clean(record.row[index])).forEach((index) => {
      const item = document.createElement("li");
      item.textContent = `${clean(headers[index])}: ${clean(record.row[index])}`;
      list.append(item);
    });
    return [heading, list];
  });
  if (preview.length) textPanel.replaceChildren(...preview);
  else showPreviewMessage("No output generated.");
  htmlPanel.textContent = output;
}

function loadTable(table) {
  table = table.map((row) => (Array.isArray(row) ? row.map(marinCleanText) : row));
  headers = table[0] || [];
  rows = table.slice(1).filter((row) => Array.isArray(row) && row.some((value) => clean(value)));
  if (!headers.length || !rows.length) {
    // Nothing from an earlier file may stay behind to be copied or downloaded.
    clearResult();
    steps.setComplete("upload", false);
    setFileStatus("No usable data found.");
    return;
  }
  renderMapping();
  buildOutput();
  setFileStatus("");
  steps.setComplete("upload");
  steps.go("design");
}

function clearResult() {
  headers = [];
  rows = [];
  output = "";
  outputText = "";
  outputMarkdown = "";
  fieldList.replaceChildren();
  textPanel.replaceChildren();
  htmlPanel.textContent = "";
}

// Excel stores dates, percents and money as plain numbers with a format. Use the text the spreadsheet shows
// (3/5/2026, 25%, $1,234.50). A cell with no format of its own keeps its stored number, so a long ID stays whole.
function keepShownValues(sheet) {
  Object.keys(sheet).forEach((address) => {
    const cell = sheet[address];
    if (address.startsWith("!") || cell.t !== "n" || !cell.z || cell.z === "General" || cell.w === undefined) return;
    cell.t = "s";
    // Money formats pad with spaces to line up columns; the padding is not part of the value.
    cell.v = cell.w.replace(/\s+/g, " ").trim();
  });
  return sheet;
}

// The spreadsheet reader is 880 KB to unpack and most files are CSV or JSON, so it is fetched when an Excel file is chosen,
// not with the page (loading it first held the page back about 1.7 seconds).
let sheetJsLoading = null;
function loadSheetJs() {
  if (window.XLSX) return Promise.resolve();
  sheetJsLoading ||= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "vendor/xlsx.full.min.js";
    script.onload = resolve;
    script.onerror = () => { sheetJsLoading = null; reject(new Error("The spreadsheet reader did not load.")); };
    document.head.append(script);
  });
  return sheetJsLoading;
}

async function handleSelectedFile(file) {
  if (!file) return;
  const type = detectFileType(file);
  if (type === "unknown") {
    setFileStatus("Unsupported file type. Upload .csv, .xlsx, .xls, or .json.");
    return;
  }
  setFileStatus(`Reading ${type.toUpperCase()} file...`);
  try {
    if (type === "xlsx") {
      await loadSheetJs();
      // cellNF keeps each cell's number format; dateNF writes Excel's plain "date" format with a four-digit year.
      const workbook = XLSX.read(await file.arrayBuffer(), { type: "array", cellNF: true, dateNF: "m/d/yyyy" });
      const sheet = workbook.Sheets[workbook.SheetNames[0]];
      loadTable(XLSX.utils.sheet_to_json(keepShownValues(sheet), { header: 1, defval: "" }));
      return;
    }
    const { text } = await marinReadText(file);
    loadTable(type === "json" ? parseJson(text) : parseCsv(text));
  } catch (error) {
    console.error(error);
    setFileStatus(type === "xlsx" ? "Could not read the spreadsheet file." : `Could not read the ${type.toUpperCase()} file.`);
  }
}

// The shell script is deferred, so its helpers and the started steps exist once the page has been read.
document.addEventListener("DOMContentLoaded", () => {
  steps = marinSteps(document.querySelector("nav[data-steps]"));
  marinUpload({
    button: browseFilesButton,
    input: fileInput,
    accept: [".csv", ".xlsx", ".xls", ".json"],
    onFile: handleSelectedFile,
    onMessage: setFileStatus,
  });
});
generatePreviewButton.addEventListener("click", () => {
  try {
    buildOutput();
    setFileStatus("");
  } catch (error) {
    console.error(error);
    setFileStatus("Could not generate preview.");
  }
});
// Copy and Download say what to do when there is no output, instead of reporting success.
function hasOutput(action) {
  if (output) return true;
  setFileStatus(`There is nothing to ${action}. Load a file first.`);
  return false;
}
async function copyOutput(label, copy) {
  if (!hasOutput("copy")) return;
  setFileStatus((await copy()) ? `Copied ${label}.` : `Could not copy ${label}.`);
}
copyRichTextButton.addEventListener("click", () => copyOutput("rich text", () => marinCopyRich(outputText || "", output || "")));
copyHtmlButton.addEventListener("click", () => copyOutput("HTML", () => marinCopyText(output || "")));
document.querySelector("#copy-md").addEventListener("click", () => copyOutput("Markdown", () => marinCopyText(outputMarkdown || "")));
function downloadOutput(content, extension, label) {
  if (!hasOutput("download")) return;
  marinDownload({ content: content || "", name: `marinmagic-output.${extension}` });
  setFileStatus(`${label} file downloaded.`);
}
downloadHtmlButton.addEventListener("click", () => downloadOutput(output, "html", "HTML"));
document.querySelector("#download-text").addEventListener("click", () => downloadOutput(outputText, "txt", "Text"));
document.querySelector("#download-md").addEventListener("click", () => downloadOutput(outputMarkdown, "md", "Markdown"));
// Reset starts over: the file is cleared, Design and Preview wait for a new one, and the person is back at Upload.
resetToolButton.addEventListener("click", () => {
  fileInput.value = "";
  clearResult();
  steps.setComplete("upload", false);
  setFileStatus("File cleared.");
  steps.go("upload");
});
setupTabs(previewTabs, () => undefined);
