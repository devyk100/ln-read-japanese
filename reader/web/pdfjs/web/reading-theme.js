const modes = ["system", "light", "dark"];
const themeKey = "pdf-reader:appearance";

function applyTheme(mode) {
  document.documentElement.dataset.readingTheme = mode;
}

const initialMode = localStorage.getItem(themeKey);
applyTheme(modes.includes(initialMode) ? initialMode : "system");

function connectTheme(control) {
  control.value = document.documentElement.dataset.readingTheme;
  control.addEventListener("change", () => {
    applyTheme(control.value);
    localStorage.setItem(themeKey, control.value);
  });
}

const libraryTheme = document.querySelector("#reading-theme");
if (libraryTheme) connectTheme(libraryTheme);

document.addEventListener("webviewerloaded", () => {
  // Keep high-DPI page canvases from consuming excessive memory at high zoom.
  globalThis.PDFViewerApplicationOptions?.set("maxCanvasPixels", 8 * 1024 * 1024);
}, {once: true});
