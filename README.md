# Japanese light novel reader

Open, search and copy Japanese from the original PDF pages. The reader supports notes, configurable AI handoff, and night mode for indexed text pages. Notes live in the current browser. Export and import them from the Notes panel when moving between the local reader and GitHub Pages.

## Run locally

```sh
python reader/serve.py
```

Open [the local library](http://127.0.0.1:8765/). The library uses a repaired PDF when one is present. The browser gets PDF.js and its fonts from the same server.

## Publish on GitHub Pages

1. Push the project to the repository's `main` branch.
2. In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**.
3. In **Actions**, open **Publish reader to GitHub Pages** and choose **Run workflow** on `main`.
4. Open the URL shown on the completed deployment. Run the workflow again after changes you want to publish.

The workflow builds a static library and includes one PDF per volume. The repository also carries the originals, intermediate data, and project history. The published library and its PDFs are publicly reachable.

Preview the static build from a new output directory with:

```sh
python reader/build_pages.py
python -m http.server 8080 --directory _site
```

Open [the preview](http://127.0.0.1:8080/). Use an empty output path for each build. PDF.js is bundled under its [Apache 2.0 license](reader/web/pdfjs/LICENSE).
