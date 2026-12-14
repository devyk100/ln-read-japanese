"use strict";

const byId = id => document.getElementById(id);
const text = byId("text");
const hover = byId("hover-card");
const side = byId("side");
const sideContent = byId("side-content");
const volume = byId("volume");
const chapter = byId("chapter");
const media = matchMedia("(max-width: 53rem)");
const book = { library: [], dictionary: { words: {}, kanji: {} } };
let source;
let active;
let pinned;
let sheetScroll;
let loadSequence = 0;
let bookmarkTimer;
let words = new Map();
let sentences = new Map();

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function action(label, handle) {
  const button = element("button", label);
  button.type = "button";
  button.addEventListener("click", handle);
  return button;
}

async function readJSON(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(response.status);
  return await response.json();
}

function loadPreference(key, fallback) {
  try { return localStorage.getItem(key) ?? fallback; }
  catch { return fallback; }
}

function savePreference(key, value) {
  try { localStorage.setItem(key, value); }
  catch { /* Reading remains usable if storage is unavailable. */ }
}

function shortName(item) {
  return item.file.split("/").at(-1).replace(/\.pdf$/, "");
}

function setSourcePage(page) {
  byId("source-link").href = "/pdf/" + source.id + "#page=" + page;
}

function showSourceFallback(page) {
  setSourcePage(page);
  const container = byId("source-view");
  const image = element("img");
  image.src = "/page?volume=" + source.id + "&number=" + page;
  image.alt = "Original PDF page " + page;
  image.addEventListener("error", () => {
    image.replaceWith(element("p", "The page preview could not load. Use Original PDF to open the file."));
  });
  container.replaceChildren(image);
  container.hidden = false;
}

function clearHover() {
  active?.removeAttribute("data-active");
  active = undefined;
  hover.hidden = true;
  delete hover.dataset.word;
}

function hideSide(restoreFocus = false, restoreScroll = true) {
  const previous = pinned;
  pinned?.closest(".sentence")?.removeAttribute("data-explaining");
  side.hidden = true;
  pinned = undefined;
  if (restoreScroll && sheetScroll && Math.abs(window.scrollY - sheetScroll.after) < 2) {
    window.scrollTo(0, sheetScroll.before);
  }
  if (restoreScroll) sheetScroll = undefined;
  if (restoreFocus && previous?.isConnected) previous.focus({ preventScroll: true });
}

function hiragana(kana) {
  return kana.replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0) - 0x60));
}

function readingData(record) {
  const t = record.token;
  const candidate = t.candidates[0];
  const printed = record.sentence.ruby.filter(r => t.start <= r.start && r.end <= t.end);
  const form = candidate.reading === "*" ? "" : hiragana(candidate.reading);
  const wordEntries = book.dictionary.words;
  const candidates = wordEntries[t.surface] ?? wordEntries[candidate.lemma] ?? [];
  const views = candidates.filter(entry => form === hiragana(entry.reading));
  const definition = (views.length ? views : candidates)[0];
  const rubyCoversToken = printed.reduce((length, r) => length + r.end - r.start, 0) === t.end - t.start;
  const reading = record.note?.reading ||
    (rubyCoversToken ? printed.map(r => r.reading).join("") : form || definition?.reading);
  return { printed, reading, candidate, definition, form };
}

function fillOverview(target, node) {
  const record = words.get(node.dataset.word);
  const data = readingData(record);
  const heading = element("strong", record.token.surface);
  heading.lang = "ja";
  const reading = element("span", data.reading ? " · " + data.reading : "");
  reading.lang = "ja";
  target.append(heading, reading);
  const gloss = record.note?.gloss || data.definition?.senses[0] ||
    (data.candidate.pos.includes("固有名詞") ? "Proper name" : "No dictionary entry");
  target.append(element("div", gloss));
  if (!record.note?.gloss && data.definition) target.append(element("small", "Dictionary"));
}

function showHover(target, event) {
  if (active === target || pinned || (getSelection()?.type === "Range")) return;
  clearHover();
  active = target;
  active.dataset.active = "";
  hover.dataset.word = target.dataset.word;
  hover.replaceChildren();
  fillOverview(hover, target);
  const parts = [];
  for (const glyph of new Set(words.get(target.dataset.word).token.surface)) {
    const meaning = book.dictionary.kanji[glyph]?.meanings[0];
    if (meaning) parts.push(glyph + " · " + meaning);
  }
  if (parts.length) hover.append(element("small", parts.join("　")));
  hover.append(action("Keep open", () => showWord(target)));
  hover.hidden = false;
  const rect = hover.getBoundingClientRect();
  const width = document.documentElement.clientWidth;
  const height = document.documentElement.clientHeight;
  hover.style.left = Math.max(8, Math.min(event.clientX + 14, width - rect.width - 8)) + "px";
  hover.style.top = Math.max(8, event.clientY + rect.height + 18 < height ?
    event.clientY + 18 : event.clientY - rect.height - 12) + "px";
}

function revealSide(anchor, title, focus = true) {
  clearHover();
  hideSide(false, false);
  pinned = anchor;
  side.dataset.word = anchor.dataset.word || "";
  const sentence = sentences.get(anchor.closest(".sentence")?.id);
  if (sentence) setSourcePage(sentence.pages[0]);
  side.hidden = false;
  byId("side-title").textContent = title;
  sideContent.replaceChildren();
  const box = anchor.getClientRects()[0];
  if (media.matches && box && box.bottom > side.getBoundingClientRect().top - 12) {
    const before = sheetScroll?.before ?? window.scrollY;
    window.scrollBy(0, box.bottom - side.getBoundingClientRect().top + 18);
    sheetScroll = { before, after: window.scrollY };
  }
  if (focus) byId("close-side").focus({ preventScroll: true });
}

function showWord(node) {
  const record = words.get(node.dataset.word);
  const { printed, candidate, definition, form } = readingData(record);
  revealSide(node, record.token.surface);
  const overview = element("div");
  fillOverview(overview, node);
  sideContent.append(overview);
  const detail = element("details");
  detail.append(element("summary", "Word details"));
  if (printed.length) detail.append(element("p", "Printed ruby · " + printed.map(r => r.reading).join(" / ")));
  if (form && form !== printed.map(r => r.reading).join("")) detail.append(element("p", "Dictionary reading · " + form));
  if (candidate.lemma !== "*") detail.append(element("p", "Dictionary form · " + candidate.lemma));
  if (record.note?.inflection) detail.append(element("p", record.note.inflection));
  if (definition?.senses.length > 1) {
    const senses = element("ul", "", "term-list");
    definition.senses.slice(1).forEach(sense => senses.append(element("li", sense)));
    detail.append(senses);
  }
  if (record.note?.kanji) sideContent.append(element("p", record.note.kanji));
  for (const glyph of new Set(record.token.surface)) {
    const info = book.dictionary.kanji[glyph];
    if (info) sideContent.append(element("p", glyph + " · " + info.meanings.join(", ") +
      (info.readings.length ? " · " + info.readings.join("、") : "") + " · " + info.strokes + " strokes"));
  }
  sideContent.append(detail);
  for (const expression of record.sentence.note?.expressions ?? []) {
    if (expression.words.includes(node.dataset.word)) {
      const phrase = expression.words.map(id => words.get(id).token.surface).join(" … ");
      sideContent.append(element("strong", phrase), element("p", expression.explanation));
    }
  }
  const actions = element("div", "", "card-actions");
  actions.append(action("Explain sentence", () => showSentence(record.sentence, node)));
  sideContent.append(actions);
}

function showSentence(sentence, anchor) {
  revealSide(anchor, "Sentence notes");
  anchor.closest(".sentence")?.setAttribute("data-explaining", "");
  const excerpt = element("p", sentence.text);
  excerpt.lang = "ja";
  sideContent.append(excerpt);
  if (sentence.note) {
    sideContent.append(element("p", sentence.note.translation), element("p", sentence.note.explanation));
    for (const id of sentence.note.citations ?? []) {
      const earlier = sentences.get(id);
      const preview = element("details");
      preview.append(element("summary", "Earlier in the chapter · PDF p. " + earlier.pages[0]));
      const quote = element("p", earlier.text);
      quote.lang = "ja";
      preview.append(quote);
      sideContent.append(preview);
    }
  } else {
    sideContent.append(element("p", "Sentence notes are being prepared."));
  }
  const link = element("a", "Original PDF · p. " + sentence.pages[0], "card-source");
  link.href = "/pdf/" + source.id + "#page=" + sentence.pages[0];
  link.target = "_blank";
  link.rel = "noopener";
  sideContent.append(link);
}

function renderSentence(sentence) {
  const group = element("span", "", "sentence");
  group.id = sentence.id;
  const noteByWord = new Map(sentence.note?.words.map(note => [note.id, note]) ?? []);
  const glyphs = Array.from(sentence.text);
  for (const token of sentence.tokens) {
    if (!token.id) {
      group.append(document.createTextNode(token.surface));
      continue;
    }
    const node = element("span", "", "lookup");
    node.dataset.word = token.id;
    node.tabIndex = -1;
    words.set(token.id, { token, sentence, note: noteByWord.get(token.id), node });
    let start = token.start;
    for (const ruby of sentence.ruby.filter(r => r.start >= token.start && r.end <= token.end)) {
      node.append(glyphs.slice(start, ruby.start).join(""));
      const printed = element("ruby", glyphs.slice(ruby.start, ruby.end).join(""));
      printed.append(element("rt", ruby.reading));
      node.append(printed);
      start = ruby.end;
    }
    node.append(glyphs.slice(start, token.end).join(""));
    group.append(node);
  }
  return group;
}

function printedPage(id, page) {
  const figure = element("figure", "", "printed-page");
  figure.id = id + "-page-" + page;
  figure.dataset.page = page;
  const image = element("img");
  image.alt = shortName(source) + " · PDF page " + page;
  image.width = 612;
  image.height = 792;
  image.loading = page === 1 ? "eager" : "lazy";
  image.src = "/page?volume=" + source.id + "&number=" + page;
  figure.append(image);
  const caption = element("figcaption");
  const original = element("a", "Open PDF page " + page + " to select text");
  original.href = "/pdf/" + source.id + "#page=" + page;
  original.target = "_blank";
  original.rel = "noopener";
  caption.append(original);
  figure.append(caption);
  return figure;
}

function showPassage(packet, notes, nextPage, end) {
  const bySentence = new Map(notes?.map(note => [note.id, note]) ?? []);
  const plates = [...(packet.facsimiles ?? [])];
  const represented = new Set(plates.map(plate => plate.page));
  for (const sentence of packet.sentences) {
    for (const page of sentence.pages) represented.add(page);
  }
  for (let page = packet.pages[0]; page <= packet.pages.at(-1); page++) {
    if (represented.has(page)) continue;
    const prior = packet.sentences.findLast(sentence => sentence.pages[0] < page);
    plates.push({page, after: prior?.id ?? null});
  }
  plates.sort((a, b) => a.page - b.page);
  let plateIndex = 0;
  let region, paragraph, mode, block;
  const insertPlates = after => {
    while (plates[plateIndex]?.after === after) {
      text.append(printedPage(packet.id, plates[plateIndex++].page));
      mode = undefined;
    }
  };
  insertPlates(null);
  for (const sentence of packet.sentences) {
    sentence.note = bySentence.get(sentence.id);
    sentences.set(sentence.id, sentence);
    if (mode !== sentence.writingMode) {
      mode = sentence.writingMode;
      region = element("section", "", "region " + mode);
      region.dir = "ltr";
      text.append(region);
      block = undefined;
    }
    if (block !== sentence.block) {
      block = sentence.block;
      paragraph = element("p");
      region.append(paragraph);
    }
    paragraph.append(renderSentence(sentence));
    insertPlates(sentence.id);
  }
  for (let page = nextPage; page < end; page++) {
    text.append(printedPage(packet.id, page));
  }
  const saved = document.getElementById(loadPreference("position:" + packet.id, ""));
  const restore = saved?.querySelector(".lookup") ?? words.values().next().value?.node;
  if (restore) restore.tabIndex = 0;
  if (saved && (saved !== text.querySelector(".sentence") || byId("opening-pages").childElementCount)) {
    saved.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
}

function updatePosition() {
  const opening = [...document.querySelectorAll(".printed-page")].find(node => {
    const box = node.getBoundingClientRect();
    return box.bottom > 70 && box.top < innerHeight / 2;
  });
  if (opening) {
    setSourcePage(Number(opening.dataset.page));
    savePreference("position:" + chapter.value, opening.id);
    return;
  }
  const visible = [...text.querySelectorAll(".sentence")].find(s =>
    [...s.getClientRects()].some(r => r.bottom > 70 && r.top < innerHeight &&
      r.right > text.getBoundingClientRect().left && r.left < text.getBoundingClientRect().right));
  const current = pinned?.closest(".sentence") ?? visible;
  if (!current) return;
  const sentence = sentences.get(current.id);
  setSourcePage(sentence.pages[0]);
  if (!pinned) savePreference("position:" + chapter.value, current.id);
}

async function openChapter(id) {
  const sequence = ++loadSequence;
  clearTimeout(bookmarkTimer);
  clearHover();
  hideSide();
  words = new Map();
  sentences = new Map();
  text.replaceChildren();
  byId("opening-pages").replaceChildren();
  byId("source-view").hidden = true;
  byId("next").replaceChildren();
  byId("message").textContent = "";
  byId("chapter-title").textContent = "";
  window.scrollTo(0, 0);
  if (!id) {
    byId("chapter-title").textContent = shortName(source);
    byId("message").textContent = "Read this volume in the original PDF.";
    showSourceFallback(1);
    return;
  }
  const meta = source.chapters.find(item => item.id === id);
  savePreference("chapter:" + source.id, id);
  setSourcePage(meta.pages[0]);
  try {
    const result = await readJSON("/chapter/" + id);
    if (sequence !== loadSequence) return;
    byId("chapter-title").textContent = result.packet.title;
    if (source.chapters[0].id === id) {
      for (let page = 1; page < meta.pages[0]; page++) {
        byId("opening-pages").append(printedPage(id, page));
      }
    }
    const nextPage = meta.pages.at(-1) + 1;
    const following = source.chapters.filter(item => item.pages[0] >= nextPage)
      .sort((a, b) => a.pages[0] - b.pages[0])[0];
    const end = following?.pages[0] ?? source.pages + 1;
    showPassage(result.packet, result.notes, nextPage, end);
    if (following) {
      byId("next").append(action(following.title + " →", () => {
        chapter.value = following.id;
        openChapter(following.id);
      }));
      return;
    }
  } catch {
    if (sequence !== loadSequence) return;
    byId("chapter-title").textContent = meta.title;
    byId("message").textContent = "The prepared chapter could not load. The original page is below.";
    showSourceFallback(meta.pages[0]);
  }
}

function setVolume(id) {
  source = book.library.find(item => item.id === id);
  if (!source) return;
  volume.value = id;
  savePreference("volume", id);
  byId("current-volume").textContent = shortName(source);
  chapter.replaceChildren();
  for (const item of source.chapters) chapter.add(new Option(item.title, item.id));
  if (!source.chapters.length) chapter.add(new Option("Original PDF", ""));
  const saved = loadPreference("chapter:" + id, "");
  if (source.chapters.some(item => item.id === saved)) chapter.value = saved;
  openChapter(chapter.value);
}

function scrollEvent() {
  clearHover();
  clearTimeout(bookmarkTimer);
  bookmarkTimer = setTimeout(updatePosition, 110);
}

text.addEventListener("pointerover", event => {
  const node = event.target.closest(".lookup");
  if (event.pointerType === "mouse" && node) showHover(node, event);
});
text.addEventListener("click", event => {
  if (getSelection()?.type === "Range") return;
  const node = event.target.closest(".lookup");
  if (node && !event.shiftKey) showWord(node);
  else {
    const sentence = event.target.closest(".sentence");
    if (sentence) showSentence(sentences.get(sentence.id), node ?? sentence.querySelector(".lookup") ?? sentence);
  }
});
text.addEventListener("focusin", event => {
  const node = event.target.closest(".lookup");
  if (!node) return;
  const former = text.querySelector('.lookup[tabindex="0"]');
  if (former && former !== node) former.tabIndex = -1;
  node.tabIndex = 0;
});
text.addEventListener("keydown", event => {
  const node = event.target.closest(".lookup");
  if (!node || (event.shiftKey && event.key.startsWith("Arrow")) ||
      event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    const record = words.get(node.dataset.word);
    if (event.shiftKey) showSentence(record.sentence, node);
    else showWord(node);
  } else if (["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].includes(event.key)) {
    event.preventDefault();
    const vertical = node.closest(".vertical-rl");
    const back = event.key === "ArrowUp" || event.key === (vertical ? "ArrowRight" : "ArrowLeft");
    const all = [...words.values()];
    all[all.findIndex(record => record.node === node) + (back ? -1 : 1)]?.node.focus();
  }
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    clearHover();
    hideSide(true);
  }
});
document.addEventListener("click", event => {
  if (event.composedPath().includes(hover)) return;
  if (!hover.hidden && !event.target.closest(".lookup")) clearHover();
  if (!side.hidden && !event.composedPath().includes(side) && !event.target.closest(".sentence")) hideSide();
});
document.addEventListener("selectionchange", () => {
  if (getSelection()?.type === "Range") clearHover();
});
document.addEventListener("copy", event => {
  const selection = getSelection();
  if (!event.clipboardData || !selection?.rangeCount || selection.isCollapsed ||
      !text.contains(selection.anchorNode) || !text.contains(selection.focusNode)) return;
  const fragment = selection.getRangeAt(0).cloneContents();
  fragment.querySelectorAll("rt, rp").forEach(node => node.remove());
  fragment.querySelectorAll("p").forEach(node => node.append("\n"));
  event.clipboardData.setData("text/plain", fragment.textContent.replace(/\n$/, ""));
  event.preventDefault();
});
document.addEventListener("scroll", scrollEvent, { capture: true, passive: true });
window.addEventListener("resize", clearHover);
byId("close-side").onclick = () => hideSide(true);
volume.onchange = () => setVolume(volume.value);
chapter.onchange = () => openChapter(chapter.value);
let fontSize = Number(loadPreference("font-size", 24)) || 24;
function size(delta) {
  const anchor = pinned ?? [...text.querySelectorAll(".sentence")].find(node => {
    const rect = node.getBoundingClientRect();
    return rect.bottom > 70 && rect.top < innerHeight;
  });
  const before = anchor?.getBoundingClientRect().top;
  fontSize = Math.max(16, Math.min(42, fontSize + delta));
  document.documentElement.style.setProperty("--prose-size", fontSize + "px");
  savePreference("font-size", fontSize);
  if (anchor && delta) window.scrollBy(0, anchor.getBoundingClientRect().top - before);
  clearHover();
}
byId("size-down").onclick = () => size(-2);
byId("size-up").onclick = () => size(2);
size(0);
Promise.all([readJSON("/library.json"), readJSON("/dictionary.json").catch(() => book.dictionary)])
  .then(([catalog, dictionary]) => {
    book.library = catalog;
    book.dictionary = dictionary;
    for (const item of catalog) volume.add(new Option(shortName(item), item.id));
    const saved = loadPreference("volume", "bookworm-01");
    setVolume(catalog.some(item => item.id === saved) ? saved : "bookworm-01");
  })
  .catch(() => { byId("message").textContent = "Could not open the library. Reload the local reader to retry."; });
