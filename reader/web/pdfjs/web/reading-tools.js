const file = new URLSearchParams(location.search).get("file");
const volume = file?.match(/^(?:\/pdf\/|\.\.\/\.\.\/pdf\/)(bookworm|monogatari)-(\d+)(?:\.pdf)?$/);
const book = volume ? `/pdf/${volume[1]}-${volume[2]}` : file;
const container = document.querySelector("#viewerContainer");
const actions = document.createElement("nav");
actions.id = "reading-actions";
actions.setAttribute("aria-label", "Reading actions");
const library = document.createElement("a");
library.href = "../../";
library.textContent = "Library";
const header = document.createElement("header");
header.id = "book-header";
const title = document.createElement("h1");
title.textContent = volume
  ? (volume[1] === "bookworm" ? "Ascendance of a Bookworm" : "Monogatari") + " · " + volume[2]
  : "PDF reader";
header.append(library, title);
const dialog = document.createElement("dialog");
dialog.id = "reading-notes";
const status = document.createElement("output");
status.setAttribute("aria-live", "polite");
document.body.prepend(header);
document.body.append(actions, dialog);
const theme = document.createElement("select");
theme.setAttribute("aria-label", "Appearance");
for (const [label, value] of [["System", "system"], ["Day", "light"], ["Night", "dark"]]) {
  theme.add(new Option(label, value));
}
connectTheme(theme);
header.append(theme);

function button(parent, label, handler) {
  const control = document.createElement("button");
  control.textContent = label;
  control.addEventListener("click", handler);
  parent.append(control);
  return control;
}

const notesKey = "pdf-reader:notes";
let passage;
let notes = [];
let assistant;
const verticalOcrHeadings = new Map([
  ["/pdf/bookworm-01", new Set([344, 358])],
  ["/pdf/bookworm-02", new Set([375, 392])],
]);
try { notes = JSON.parse(localStorage.getItem(notesKey) || "[]"); }
catch { status.textContent = "Saved notes could not load."; }

function saveNotes(next) {
  try {
    localStorage.setItem(notesKey, JSON.stringify(next));
    notes = next;
    return true;
  } catch {
    status.textContent = "Could not save notes on this device.";
    return false;
  }
}

function normalizeText(raw) {
  return raw.replaceAll("\0", "")
    .replace(/[⺀-⿕︐-︟︰-﹏]/gu, char => char.normalize("NFKC"));
}

function selectedText(range) {
  const root = range.commonAncestorContainer;
  const scope = root.nodeType === Node.TEXT_NODE ? root.parentElement : root;
  if (!scope) return "";
  const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT);
  const chunks = [];
  for (let node = walker.currentNode.nodeType === Node.TEXT_NODE ? walker.currentNode : walker.nextNode();
       node; node = walker.nextNode()) {
    if (!node.nodeValue || !range.intersectsNode(node)) continue;
    const layer = node.parentElement?.closest(".textLayer");
    if (!layer || !container.contains(layer)) continue;
    const startOffset = node === range.startContainer ? range.startOffset : 0;
    const endOffset = node === range.endContainer ? range.endOffset : node.nodeValue.length;
    if (startOffset >= endOffset) continue;
    const raw = node.nodeValue.slice(startOffset, endOffset);
    const clean = normalizeText(raw);
    if (!clean.trim()) continue;
    const span = node.parentElement.closest('span[role="presentation"]') || node.parentElement;
    const fs = parseFloat(getComputedStyle(span).fontSize) || 0;
    chunks.push({ clean, span, page: span.closest(".page"), fs, rect: span.getBoundingClientRect() });
  }
  if (!chunks.length) return normalizeText(range.toString()).trim();
  const baseChunks = chunks.filter((c, i) => {
    if (!c.fs || !/^[\sぁ-ゟァ-ヿー・﹅﹆]+$/u.test(c.clean)) return true;
    const lo = Math.max(0, i - 14);
    const hi = Math.min(chunks.length, i + 15);
    for (let j = lo; j < hi; j++) {
      if (j === i) continue;
      const b = chunks[j];
      if (b.page !== c.page || b.fs < c.fs * 1.6 || b.fs > c.fs * 2.5) continue;
      if (/^[\sぁ-ゟァ-ヿー・﹅﹆]+$/u.test(b.clean) && b.fs < 16) continue;
      const horiz = c.rect.right >= b.rect.left - b.fs * .5 && c.rect.left <= b.rect.right + b.fs * .5 &&
        Math.abs(c.rect.top - b.rect.top) <= b.fs * 1.25;
      const vert = c.rect.bottom >= b.rect.top - b.fs * .5 && c.rect.top <= b.rect.bottom + b.fs * .5 &&
        Math.abs(c.rect.left - b.rect.left) <= b.fs * 1.6;
      if (horiz || vert) return false;
    }
    return true;
  });
  const kept = baseChunks.length ? baseChunks : chunks;
  const singleGlyph = kept.length >= 2 &&
    kept.filter(c => Array.from(c.clean.trim()).length <= 2 &&
      (Array.from(c.clean.trim()).length <= 1 || /^[…‥─―ー]+$/u.test(c.clean.trim()))).length >= kept.length * .7;
  if (singleGlyph) {
    return kept.map((chunk, index) => {
      const pageBreak = index > 0 && kept[index - 1].page !== chunk.page;
      return (pageBreak ? "\n" : "") + chunk.clean.trim();
    }).join("");
  }
  let out = "";
  let prev = null;
  for (const c of kept) {
    if (prev && (c.page !== prev.page || c.rect.top - prev.rect.top > Math.min(prev.fs || 12, c.fs || 12) * .6)) {
      out += "\n";
    }
    out += c.clean;
    prev = c;
  }
  return out.trim();
}

function capture() {
  const selection = getSelection();
  if (!selection?.rangeCount || selection.isCollapsed) return;
  const range = selection.getRangeAt(0);
  const start = range.startContainer.parentElement?.closest(".textLayer");
  const end = range.endContainer.parentElement?.closest(".textLayer");
  if (!start || !end || !container.contains(start) || !container.contains(end)) return;
  const page = Number(start.closest(".page").dataset.pageNumber);
  let text = selectedText(range);
  if (start === end && verticalOcrHeadings.get(book)?.has(page)) text = text.replace(/\s/gu, "");
  if (!text) return;
  passage = { book, page, text };
  status.textContent = "";
  for (const control of selectionControls) control.hidden = false;
  return passage;
}

function fallbackCopy(text) {
  const field = document.createElement("textarea");
  field.value = text;
  field.readOnly = true;
  actions.append(field);
  field.select();
  const copied = document.execCommand("copy");
  if (copied) field.remove();
  else field.setAttribute("aria-label", "Selected passage to copy manually");
  return copied;
}

async function copy() {
  const text = passage.text;
  try {
    await navigator.clipboard.writeText(text);
    status.textContent = "Copied";
  } catch {
    status.textContent = fallbackCopy(text) ? "Copied" : "Select and copy from the text box.";
  }
}

function showNotes(edit = false, selected = passage, original = null) {
  dialog.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = edit ? (original ? "Edit note" : "Add note") : "Notes for this book";
  dialog.append(heading);
  button(dialog, "Close", () => dialog.close());
  if (edit) {
    const quote = document.createElement("blockquote");
    quote.textContent = selected.text || "Page " + selected.page;
    const field = document.createElement("textarea");
    field.setAttribute("aria-label", "Personal note");
    field.value = original?.note ?? "";
    dialog.append(quote, field);
    button(dialog, "Save note", () => {
      const updated = {...selected, note: field.value.trim()};
      if (updated.note && saveNotes(original ? notes.map(n => n === original ? updated : n) : [...notes, updated])) {
        dialog.close();
        status.textContent = "Note saved";
      }
    });
  } else {
    const filter = document.createElement("input");
    filter.type = "search";
    filter.placeholder = "Search quotes and notes";
    filter.setAttribute("aria-label", filter.placeholder);
    dialog.append(filter);
    button(dialog, "Add page note", () => showNotes(true, {book, page: PDFViewerApplication.page, text: ""}));
    const list = document.createElement("section");
    list.className = "notebook";
    dialog.append(list);
    function renderNotes() {
      list.replaceChildren();
      const term = filter.value.trim().normalize("NFKC").toLocaleLowerCase();
      const items = notes.filter(item => item.book === book &&
        [item.note, item.text, String(item.page)].some(value =>
          value.normalize("NFKC").toLocaleLowerCase().includes(term))).sort((a, b) => a.page - b.page);
      if (!items.length) list.textContent = term ? "No matching notes." : "No notes in this book yet.";
      for (const item of items) {
        const entry = document.createElement("article");
        const quote = document.createElement("blockquote");
        quote.textContent = item.text;
        const body = document.createElement("p");
        body.textContent = item.note;
        button(entry, "Page " + item.page, () => {
          globalThis.PDFViewerApplication.page = item.page;
          dialog.close();
        });
        if (item.text) entry.append(quote);
        entry.append(body);
        button(entry, "Edit", () => showNotes(true, item, item));
        button(entry, "Delete", () => {
          if (window.confirm("Delete this note?") && saveNotes(notes.filter(n => n !== item))) renderNotes();
        });
        list.append(entry);
      }
    }
    filter.addEventListener("input", renderNotes);
    renderNotes();
    if (assistant) {
      const destination = document.createElement("input");
      destination.type = "url";
      destination.setAttribute("aria-label", "Assistant URL");
      destination.value = assistant.href;
      const feedback = document.createElement("p");
      feedback.setAttribute("role", "status");
      const settings = document.createElement("details");
      const settingsTitle = document.createElement("summary");
      settingsTitle.textContent = "Assistant settings";
      settings.append(settingsTitle, destination);
      dialog.append(settings);
      button(settings, "Save assistant URL", () => {
        try {
          const url = new URL(destination.value);
          if (url.protocol !== "https:") throw new Error();
          localStorage.setItem("pdf-reader:assistant", url.href);
          assistant.href = url.href;
          feedback.textContent = "Assistant URL saved.";
        } catch { feedback.textContent = "Enter an HTTPS address."; }
      });
      settings.append(feedback);
    }
    button(dialog, "Export notes", () => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(notes, null, 2)], {type: "application/json"}));
      const link = document.createElement("a");
      link.href = url;
      link.download = "reading-notes.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".json";
    input.hidden = true;
    const message = document.createElement("p");
    message.setAttribute("role", "status");
    input.addEventListener("change", async () => {
      try {
        const imported = JSON.parse(await input.files[0].text());
        if (!Array.isArray(imported) || !imported.every(item => item &&
            typeof item.book === "string" && Number.isSafeInteger(item.page) && item.page > 0 &&
            typeof item.text === "string" && typeof item.note === "string")) throw new Error();
        const unique = new Map();
        for (const {book, page, text, note} of [...notes, ...imported]) {
          unique.set(JSON.stringify([book, page, text, note]), {book, page, text, note});
        }
        if (!saveNotes([...unique.values()])) throw new Error();
        showNotes();
      } catch { message.textContent = "Could not import this notes file."; }
    });
    button(dialog, "Import notes", () => input.click());
    dialog.append(input, message);
  }
  if (!dialog.open) dialog.showModal();
  if (edit) dialog.querySelector("textarea").focus();
}

button(header, "Notes", () => showNotes());
const controls = document.createElement("nav");
controls.id = "book-controls";
controls.setAttribute("aria-label", "Book navigation");
document.body.append(controls);
const viewerButton = (parent, label, id) =>
  button(parent, label, () => document.getElementById(id)?.click());
button(controls, "Contents", async () => {
  const app = globalThis.PDFViewerApplication;
  if (!app?.pdfDocument) return;
  dialog.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = "Contents";
  dialog.append(heading);
  button(dialog, "Close", () => dialog.close());
  const entries = document.createElement("ul");
  dialog.append(entries);
  dialog.showModal();
  const outline = await app.pdfDocument.getOutline();
  function render(items, list) {
    for (const item of items) {
      const row = document.createElement("li");
      list.append(row);
      if (item.dest) {
        button(row, item.title, () => {
          app.pdfLinkService.goToDestination(item.dest);
          dialog.close();
        });
      } else {
        row.textContent = item.title;
      }
      if (item.items.length) {
        const nested = document.createElement("ul");
        row.append(nested);
        render(item.items, nested);
      }
    }
  }
  if (outline?.length) render(outline, entries);
  const gallery = document.createElement("section");
  dialog.append(gallery);
  let edition = 0;
  async function showPages(first) {
    const version = ++edition;
    gallery.replaceChildren();
    const navigation = document.createElement("nav");
    const grid = document.createElement("div");
    grid.className = "page-gallery";
    gallery.append(navigation, grid);
    const last = Math.min(first + 5, app.pagesCount);
    button(navigation, "Earlier pages", () => showPages(first - 6)).disabled = first === 1;
    navigation.append(document.createTextNode(first + "–" + last));
    button(navigation, "Later pages", () => showPages(first + 6)).disabled = last === app.pagesCount;
    for (let n = first; n <= last; n++) {
      if (version !== edition || !dialog.open || !gallery.isConnected) return;
      const tile = button(grid, "Page " + n, () => { app.page = n; dialog.close(); });
      if (n === app.page) tile.setAttribute("aria-current", "page");
      const pdfPage = await app.pdfDocument.getPage(n);
      if (version !== edition || !dialog.open || !gallery.isConnected) return;
      const viewport = pdfPage.getViewport({scale: 120 / pdfPage.getViewport({scale: 1}).width});
      const canvas = document.createElement("canvas");
      canvas.width = Math.ceil(viewport.width);
      canvas.height = Math.ceil(viewport.height);
      tile.prepend(canvas);
      await pdfPage.render({canvasContext: canvas.getContext("2d"), viewport}).promise;
    }
  }
  const openGallery = () => showPages(1 + 6 * Math.floor((app.page - 1) / 6));
  if (outline?.length) button(dialog, "Browse pages", openGallery);
  else openGallery();
});
const findPanel = document.createElement("form");
findPanel.id = "book-find";
findPanel.hidden = true;
const findField = document.createElement("input");
findField.type = "search";
findField.placeholder = "Find in this book";
findField.setAttribute("aria-label", "Find in this book");
const matches = document.createElement("output");
matches.setAttribute("aria-live", "polite");
findPanel.append(findField, matches);
document.body.append(findPanel);
function find(previous = false, again = false) {
  globalThis.PDFViewerApplication.eventBus.dispatch("find", {
    source: findPanel, type: again ? "again" : "", query: findField.value,
    caseSensitive: false, entireWord: false, highlightAll: true,
    findPrevious: previous, matchDiacritics: false,
  });
}
const findToggle = button(controls, "Find", () => {
  if (findPanel.hidden) {
    findPanel.hidden = false;
    findField.focus();
    findField.select();
  } else closeFind();
});
function closeFind() {
  findPanel.hidden = true;
  globalThis.PDFViewerApplication.eventBus.dispatch("findbarclose", {source: findPanel});
  findToggle.focus();
}
button(findPanel, "Previous match", () => find(true, true)).type = "button";
button(findPanel, "Next match", () => find(false, true)).type = "button";
button(findPanel, "Close", closeFind).type = "button";
findField.addEventListener("input", () => {
  matches.textContent = "";
  find();
});
findPanel.addEventListener("submit", event => {
  event.preventDefault();
  find(false, true);
});
findPanel.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    event.stopPropagation();
    closeFind();
  }
});
window.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === "f" &&
      globalThis.PDFViewerApplication?.pdfDocument && !dialog.open) {
    event.preventDefault();
    event.stopImmediatePropagation();
    findPanel.hidden = false;
    findField.focus();
    findField.select();
  }
}, {capture: true});
const paging = document.createElement("div");
paging.className = "book-pagination";
controls.append(paging);
const prev = viewerButton(paging, "‹", "previous");
prev.setAttribute("aria-label", "Previous page");
const pageField = document.createElement("input");
pageField.type = "text";
pageField.inputMode = "numeric";
pageField.setAttribute("aria-label", "Page number");
paging.append(pageField);
const total = document.createElement("span");
paging.append(total);
const next = viewerButton(paging, "›", "next");
next.setAttribute("aria-label", "Next page");
const menu = document.createElement("details");
menu.id = "book-view";
const summary = document.createElement("summary");
summary.textContent = "View";
menu.append(summary);
const viewActions = document.createElement("div");
menu.append(viewActions);
controls.append(menu);
viewerButton(viewActions, "Zoom out", "zoomOutButton");
viewerButton(viewActions, "Zoom in", "zoomInButton");
button(viewActions, "Fit width", () => { PDFViewerApplication.pdfViewer.currentScaleValue = "page-width"; });
button(viewActions, "Fit page", () => { PDFViewerApplication.pdfViewer.currentScaleValue = "page-fit"; });
viewerButton(viewActions, "Highlight", "editorHighlightButton");
viewerButton(viewActions, "Rotate clockwise", "pageRotateCw");
viewerButton(viewActions, "Download PDF", "downloadButton");
viewActions.addEventListener("click", event => { if (event.target.closest("button")) menu.open = false; });

function connectViewer() {
  const app = globalThis.PDFViewerApplication;
  const syncPage = () => {
    pageField.value = app.page;
    total.textContent = "/ " + app.pagesCount;
    prev.disabled = app.page <= 1;
    next.disabled = app.page >= app.pagesCount;
  };
  app.initializedPromise.then(() => {
    app.eventBus.on("pagesinit", syncPage);
    app.eventBus.on("pagechanging", syncPage);
    app.eventBus.on("updatefindmatchescount", ({matchesCount}) => {
      matches.textContent = matchesCount.total ? matchesCount.current + " / " + matchesCount.total : "";
    });
    app.eventBus.on("updatefindcontrolstate", ({state, matchesCount}) => {
      if (!findField.value) matches.textContent = "";
      else if (state === 1) matches.textContent = "No matches";
      else if (matchesCount?.total) matches.textContent = matchesCount.current + " / " + matchesCount.total;
    });
    syncPage();
    pageField.addEventListener("change", () => {
      const number = Number(pageField.value);
      if (Number.isInteger(number) && number >= 1 && number <= app.pagesCount) app.page = number;
      syncPage();
    });
    pageField.addEventListener("keydown", event => { if (event.key === "Enter") pageField.blur(); });
    if (volume) {
      fetch("text-pages.json").then(response => response.json()).then(index => {
        const textPages = new Set(index[volume[1] + "-" + volume[2]]);
        const markPage = node => {
          if (textPages.has(Number(node.dataset.pageNumber))) node.classList.add("reader-text-page");
        };
        app.eventBus.on("pagerendered", ({source}) => markPage(source.div));
        container.querySelectorAll(".page").forEach(markPage);
      }).catch(() => {});
    }
  });
}
if (globalThis.PDFViewerApplication) connectViewer();
else document.addEventListener("webviewerloaded", connectViewer, {once: true});
const selectionControls = [
  button(actions, "Copy passage", copy),
  button(actions, "Add note", () => showNotes(true)),
];
if (navigator.share) {
  selectionControls.push(button(actions, "Share passage", async () => {
    try { await navigator.share({text: passage.text}); }
    catch (error) {
      if (error.name !== "AbortError") status.textContent = "Sharing unavailable. Use Copy passage.";
    }
  }));
}
{
  assistant = document.createElement("a");
  assistant.href = localStorage.getItem("pdf-reader:assistant") || "https://chatgpt.com/";
  assistant.target = "_blank";
  assistant.rel = "noopener";
  assistant.textContent = "Copy & open AI";
  assistant.addEventListener("click", event => {
    // Keep the clipboard write and the new tab in the same user gesture.
    if (!passage || !fallbackCopy(passage.text)) {
      event.preventDefault();
      status.textContent = "Copy the selected passage manually, then open your assistant.";
      return;
    }
    status.textContent = "Copied. Paste in your assistant.";
  });
  actions.append(assistant);
  selectionControls.push(assistant);
}
for (const control of selectionControls) control.hidden = true;
actions.append(status);
// Some vertical PDFs position one horizontal text span per upright glyph.
// Native selection then uses the left/right halves of each glyph for its
// endpoints even when the reader drags straight down the column.
let dragStart;
function isSingleGlyphSpan(node) {
  if (node?.childNodes.length !== 1 || node.firstChild.nodeType !== Node.TEXT_NODE) return null;
  const trimmed = node.textContent.trim();
  const len = Array.from(trimmed).length;
  return len === 1 || (len <= 4 && /^[…‥─―]+$/u.test(trimmed)) ? node : null;
}
function singleGlyphAt(x, y, preferredLayer = null) {
  const hits = document.elementsFromPoint(x, y);
  for (const hit of hits) {
    const direct = isSingleGlyphSpan(hit.closest('.textLayer span[role="presentation"]'));
    if (direct) return direct;
  }
  const layer = hits.map(hit => hit.closest(".textLayer")).find(Boolean) || preferredLayer;
  if (!layer) return null;
  let best = null;
  let bestDist = Infinity;
  for (const node of layer.querySelectorAll('span[role="presentation"]')) {
    if (!isSingleGlyphSpan(node)) continue;
    const r = node.getBoundingClientRect();
    const dx = Math.max(0, r.left - x, x - r.right);
    const dy = Math.max(0, r.top - y, y - r.bottom);
    const pad = Math.max(r.width, r.height) * .45;
    if (dx <= pad && dy <= pad) {
      const d = dx * dx + dy * dy;
      if (d < bestDist) {
        bestDist = d;
        best = node;
      }
    }
  }
  return best;
}
function isVerticalColumnGlyph(span) {
  const spans = [...span.closest(".textLayer").querySelectorAll('span[role="presentation"]')]
    .filter(isSingleGlyphSpan);
  const i = spans.indexOf(span);
  if (i < 0) return false;
  const a = span.getBoundingClientRect();
  for (let k = Math.max(0, i - 8); k < Math.min(spans.length, i + 9); k++) {
    if (k === i) continue;
    const r = spans[k].getBoundingClientRect();
    if (Math.abs(r.left - a.left) <= a.width * .35 &&
        Math.abs(r.top - a.top) >= a.height * .6 &&
        Math.abs(r.top - a.top) <= a.height * 2.5) {
      return true;
    }
  }
  return false;
}
container.addEventListener("mousedown", event => {
  dragStart = event.button === 0 && event.detail === 1 && !event.shiftKey &&
    !event.ctrlKey && !event.metaKey ? singleGlyphAt(event.clientX, event.clientY) : null;
});
window.addEventListener("mouseup", event => {
  const start = dragStart;
  dragStart = null;
  if (!start?.isConnected || event.button !== 0) return;
  const startLayer = start.closest(".textLayer");
  const hitLayer = document.elementFromPoint(event.clientX, event.clientY)?.closest(".textLayer");
  const end = singleGlyphAt(event.clientX, event.clientY, hitLayer || startLayer);
  if (!end || end === start) return;
  if (!isVerticalColumnGlyph(start)) return;
  if (end.closest(".textLayer") !== startLayer && !isVerticalColumnGlyph(end)) return;
  const follows = Boolean(start.compareDocumentPosition(end) & Node.DOCUMENT_POSITION_FOLLOWING);
  getSelection().setBaseAndExtent(start.firstChild, follows ? 0 : start.textContent.length,
    end.firstChild, follows ? end.textContent.length : 0);
});
let selectionTimer;
document.addEventListener("selectionchange", () => {
  clearTimeout(selectionTimer);
  selectionTimer = setTimeout(capture, 85);
});
container.addEventListener("copy", event => {
  const selection = getSelection();
  if (!selection || selection.isCollapsed || !event.clipboardData) return;
  const current = capture();
  if (current) {
    event.clipboardData.setData("text/plain", current.text);
    event.preventDefault();
    event.stopPropagation();
  }
}, {capture: true});
