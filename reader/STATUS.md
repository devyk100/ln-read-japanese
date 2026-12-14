# Reader status

## Open the reader

From the shared workspace run `python reader/serve.py` and open [Immersion Reader](http://127.0.0.1:8765/). Python, Edge, the local dictionary bundle and Japanese system fonts are available on this machine. For a new environment install dependencies using `python -m pip install -r reader/requirements.txt`. Reading works with external internet access blocked while the local server is running.

- **Bookworm 01 · プロローグ** covers the full prologue on PDF pages 11–14, with 67 sentence records. Continue in the original PDF on page 15.
- **Bookworm 01 · 新しい生活** covers pages 15–26, with 214 sentence records. The end of the prologue now opens this chapter directly. Dictionary lookup is available. Hydrogen High owns its pending contextual notes.
- **Monogatari 01 · 001** covers PDF page 8, with 12 sentence records. Continue in the original PDF on page 9.
- Hover to see a reading and dictionary gloss where available. Click or tap for word details and sentence help. From the keyboard, Enter opens the focused word, Shift+Enter opens its sentence, and Escape closes the panel. Open any of the 67 source files from the library.
- Both production annotation files passed validation and sample linguistic review. The reader serves 79 sentence notes and 1,373 word records across the two pilots.

## Flash handoff

Follow the [manifest](packets/manifest.json) and [worked example and validator instructions](packets/README.md). The current packets are Bookworm prologue v1 and Monogatari opening v3. Earlier Monogatari packet versions are superseded. V3 fixes tokenization of the name ひたぎ.

Sol can review a published Flash result alongside the Japanese using `python -X utf8 reader/review_notes.py bookworm-01-prologue`. After reviewing, run the same command with `--approve DIGEST`, using the printed digest. Reload the reader to load the approved notes. A changed result requires review of the new bytes.

## Source verification

`reader/find_chapters.py` lists candidate chapter boundaries as JSON Lines. Run it over both directories and pass the checked `first`, `last` and `layout` values to `extract_chapter.py`. The Bookworm scan found its recognizable prologue style in volumes 01–31. Volumes 32–33 have garbled text. The Monogatari rule matches editions with sequential three-digit section headings in the tested font and position. A missing candidate list requires manual review. A null end page requires a manually checked boundary. Heading detection is a guide and does not validate prose or illustrations.

```powershell
$bookwormPdfs = Get-ChildItem 'ascendance of bookworm' -Filter '*.pdf'
$monogatariPdfs = Get-ChildItem 'monogatari series' -Filter '*.pdf'
python -X utf8 reader/find_chapters.py $bookwormPdfs.FullName | Set-Content -Encoding utf8 "$env:TEMP/immersion-sol/bookworm-chapters.jsonl"
python -X utf8 reader/find_chapters.py --series monogatari $monogatariPdfs.FullName | Set-Content -Encoding utf8 "$env:TEMP/immersion-sol/monogatari-chapters.jsonl"
```

Checked candidate ranges against known heading starts in Bookworm 01 (27–39) and 22 (14–29 and 30–48), and Monogatari 01 (8–12) and 29 (10–14). The discovery command only reads the source PDFs and writes JSON Lines to standard output.

Both scans completed and their JSON Lines files are in the scratch directory above. Bookworm has 631 bounded candidates across 31 volumes. Monogatari has 424 bounded candidates across 15 volumes. Separately staged Bookworm 10's prologue from pages 13–23 and confirmed that its 117 sentences pass packet validation.

For Bookworm 01's horizontal layout, stage おうち探索 with the following PowerShell commands from the workspace. The page range is inclusive and uses PDF page numbers. The scratch packet passed validation with 230 sentences and carries the original illustration on page 36 between the surrounding prose. The next chapter starts on page 40. The command accepts an explicit range, detects image-only plates, and refuses suspect text or pages with both image and text unless explicitly marked with `--facsimile PAGE`. Review the original before promoting the scratch packet under the overnight ownership rules.

```powershell
$book = Get-ChildItem 'ascendance of bookworm' -Filter '01.*.pdf' | Select-Object -First 1
python -X utf8 reader/extract_chapter.py $book.FullName --id bookworm-01-home-exploration --title おうち探索 --pages 27 39 --output "$env:TEMP/immersion-sol/bookworm-01-home-exploration.v1.json"
```

For the vertical Meiryo layout in Bakemonogatari 01, the complete 001 section is PDF pages 8–12. The next section starts on page 13. This produced a validated 53-sentence scratch packet. Page 8 matches the text and all six ruby spans in the reviewed pilot. Page 11's rendered source confirms that 咄嗟 and its ruby continue across a column break. The command uses the heading supplied by the operator and does not discover boundaries. Before publishing the complete section, reconcile its overlap with the existing page 8 pilot and preserve access to the approved pilot notes.

```powershell
$mono = Get-ChildItem 'monogatari series' -Filter '01.*.pdf' | Select-Object -First 1
python -X utf8 reader/extract_chapter.py $mono.FullName --id monogatari-01-chapter-001 --version 2 --title 001 --pages 8 12 --layout vertical-rl --output "$env:TEMP/immersion-sol/monogatari-01-chapter-001.v2.json"
```

Vertical ruby positioning uses font geometry from the tested edition and requires visual review in each new layout. A page with both images and prose or an unsupported writing layout can be kept in sequence with `--facsimile PAGE`. Such a page is displayed in full as an original-page image. Recovering selectable prose on mixed-layout and corrupted pages is separate work.

To extend the approved Monogatari pilot without overlapping it, use this verified continuation command. It produced 41 sentences.

```powershell
python -X utf8 reader/extract_chapter.py $mono.FullName --id monogatari-01-chapter-001-continuation --title '001 continued' --pages 9 12 --layout vertical-rl --output "$env:TEMP/immersion-sol/monogatari-01-chapter-001-continuation.v1.json"
```

Verified in Edge using the scratch Bookworm payload that the page 36 illustration loads between sentences 161 and 162. Tested that the command rejects Bakemonogatari page 8 in horizontal mode and Bookworm 32 page 15 with garbled text. Existing source and packet checks passed.

- Visually checked Bookworm 01 pages 11–14, including all six printed ruby runs. Checked the continuation across pages 19–20 and the lack of selectable text on illustration page 10. The next chapter and illustration remain available through the PDF.
- Visually checked paragraph order and all six printed ruby runs on Monogatari 01 page 8. The first draft misplaced ruby where PDF text blocks split a column. The current packet groups glyphs into columns and records the visually checked reading spans.
- Compared visible openings on Bookworm 32 pages 15–16 against recovered text. `python -X utf8 reader/recover.py 32 15 16` compares embedded Meiryo outlines with the installed font and recovers character values through its character map and vertical substitutions. Four Tahoma glyphs on page 15 fall outside that recovery. The volume remains PDF-only.
- Inspected midpoint text and fonts in the other flagged volumes. Bookworm 33 page 182 and Monogatari 09 page 225, 21 page 187, 31 page 154, 32 page 169 and 33 page 328 need recovery and visual verification. Monogatari 09 uses MS Mincho.

## Browser verification

Microsoft Edge on Windows passed `python reader/browser_checks.py` at display scales 1× and 2×. The tests derive points from visible glyphs and assert occurrence IDs, including repeated 本. They exercise printed ruby, scrolling and resizing, CSS zoom at 100%, 125% and 200%, panel transitions, keyboard focus return, touch tap and scrolling, simulated rotation, PDF continuation and bookmark recall. They block external requests. Native browser zoom and physical mobile devices remain untested.

Mixed-direction rendering was tested with an artificial sequence of verified horizontal and vertical excerpts from the two pilots. A source page that actually mixes directions remains unverified. Translation and citation previews were exercised with test-only notes. Broader wrapped-word and viewport-edge coverage remains.

`python reader/source_checks.py` checks the real page break and damaged samples, verifies source packets and rejects missing words, missing sentences, outdated versions and later citations. The browser suite verifies original-page fallback on missing and invalid chapter responses.

## Coverage and dictionary sources

The other 65 volumes are PDF-only. The first prepared chapter in each pilot volume now includes the original opening pages in sequence, including the covers, illustrated plates, and front matter (Bookworm pages 1–10 and Monogatari pages 1–7). Opening pages are facsimiles. Prepared prose supports native selection and plain-text copying without ruby readings. In Edge, a drag across the full ruby-bearing first sentence kept the panel closed and the copy handler returned the base Japanese. Browser checks passed after the change. The new chapter opens from the prologue and persists through reload.

Sol owns further illustrated chapter extraction, including any illustrations embedded within later prose. Hydrogen High owns bulk language annotation. Full preparation still needs additional layout profiles, font recovery and OCR for corrupt sources, confirmed chapter boundaries and annotation packets for the remaining volumes.

The compact dictionary is a filtered derivative of JMdict and KANJIDIC2 from the Electronic Dictionary Research and Development Group. It uses jmdict-simplified release 3.6.2+20261208010459. Dictionary data is CC BY-SA 4.0. [EDRDG licence and project links](https://www.edrdg.org/edrdg/licence.html) · [jmdict-simplified release](https://github.com/scriptin/jmdict-simplified/releases/tag/3.6.2%2B20261208010459)

## Interior pages and kanji lookup, 2026-12-09

The reader now displays original PDF pages for gaps inside packets and between prepared chapters, including trailing pages. No packet or approval rewrite is required. In Edge, verified Bookworm 02 p.23 before ch01.s185 and Monogatari 15 ch005 pp.65–66 as consecutive loaded original pages at chapter end. Monogatari 01 ch005 p.75 also loaded between the p.74 and p.76 prose. A scan across the 60 extracted volumes found 37 embedded-art pages inside packet coverage without explicit facsimile entries and 291 outside packet coverage after the first prepared page (including back matter). This was a structural scan, not visual QA for all pages. Monogatari 34 p.128 has an inline graphic amid extracted prose and still needs source view for full fidelity.

Tested desktop hover and click for 和紙 in Bookworm 02 ch01.s001 and 見覚え in Monogatari 15 ch005.s001. Hover now includes compact per-character meanings. Pinned word details show kanji readings, senses and strokes immediately. Readings of names still require linguistic review: Monogatari 15 ch005.s002 splits 阿良々木 into three tokens. Full image-page text currently has no selectable lookup layer.

## Original PDF reader selection tools

Open http://127.0.0.1:8767/ on the running Sol test server. A fresh run uses python reader/serve.py and defaults to port 8765. The original library is now the main entry and the previous study reader is at /study. Added copy, native share where supported, a configurable assistant link, and per-browser notes with JSON import/export. Notes capture volume, page and selected quote.

Edge desktop verified Bookworm 02 page 22 copy of を切る。 and personal note persistence after reload. Edge emulated tablet verified using Copy passage on a selected glyph on Monogatari 01 page 74. Browser selection was set by the test for those checks. PDF rendering and text layers checked on Monogatari 01 pages 74–75, Monogatari 15 pages 65–66 and Bookworm 02 page 23, including empty text layers on illustration pages. Multi-column copy, ruby exclusion, native selection handles and OS share still need physical testing. Selection cleanup handles CJK radical lookalikes, vertical presentation forms and null characters. The optional bind flag supports listening on a selected address. The active Wi-Fi is marked Public so the test server remains loopback-only.

## Library-scale font recovery and OCR pilot

All 67 originals went through font-map repair. 46 repaired derivatives were published after every page in each matched source geometry, rotation and 36 dpi pixels. 19,027 pages passed comparison. 12,364 mappings were restored, including mapping fixes in the seven previously blocked volumes. Bookworm 32 p.15 and Monogatari 09 p.50 showed readable Japanese in Edge. Sample checks still found suspect glyphs in Monogatari 09 and 31. The queue journal is pdf-recovery/font-repair-results.jsonl.

YomiToku 0.16.3 CPU is installed in LocalAppData/ImmersionReader/yomitoku. Five image-page pilot outputs under pdf-recovery/ocr-pilot distinguish an illustration with no output from pages with text. Monogatari 34 p.5 can accept an invisible OCR layer with unchanged rendering using merge_pdf_ocr.py, but raw OCR missed entries and misread characters on that page, so its derivative stayed in scratch. The 1,262-candidate OCR queue stages outputs in pdf-recovery/ocr-queue. It does not publish them before text and alignment review.

The viewer header now holds Library, volume name, Appearance and Notes. The selection toolbar only appears after a passage is selected. Browser checks passed at 390 and 1280 px for header, Night mode, Notes and theme persistence back to Library.

## Reader navigation and Night page rendering

The custom book navigation bar replaces the visible PDF.js toolbar. Book controls expose contents, find, page jumping, zoom, fit, highlight, rotate and download. Day/Night/System apply to the reading interface, and Night also darkens 26,972 pages identified as Japanese text pages without image, shading or vector drawing operators. Pages with artwork or mixed content keep their original display colors. The filter changes display only.

In Edge, Bookworm 02 page 22 rendered with the dark filter, page 23 kept its original illustration colors, and switching back to Day removed the filter. Verified Contents, Find, page turning and Fit width using the custom UI. Tested 390 px and 1280 px widths. Capped PDF.js page canvases at 8 Mi pixels and lowered active OCR queue priority and CPU affinity. A single local 22-to-23 check took 0.13 seconds. Sustained scrolling on the user's device needs observation.

## OCR publication and vertical selection checks

Reviewed original Bookworm 01 pp.344/358 and Bookworm 02 pp.375/392 at enlarged scale, matched the OCR titles, and published searchable derivatives. All pages matched original geometry, rotation and 36 dpi pixels. Verified browser drag and clipboard for the four headings across the two passes, including normalizing the spurious spaces on pp.358 and 375. On Monogatari 09 p.50 the printed 委 was being copied as 妻. Verified the embedded MS Mincho outline and remapped the CID with repair_pdf_maps.py --glyph 13 0x1324. The volume passed full visual comparison and browser range selection copied 委員長. Direct pointer drag at that spot still needs work. Monogatari 01 p.283 direct drag copied それにしても、やっぱ、.

At the check, OCR had staged 57 of 1,262 candidates, 32 with non-empty output. These counts do not establish correctness. The CPU worker remains below normal priority on four logical processors. Selection actions now wait for a short pause in selection movement to avoid repeating clipboard string processing on every drag event.

Find and Ctrl+F now use the reader's own Japanese search panel. Contents uses a custom dialog for embedded outlines. The thumbnail fallback for books without an outline still uses the PDF.js sidebar.

## Single-agent GPU OCR, library CMap repairs, and vertical selection fixes, 2026-12-10

- **CUDA / YomiToku GPU pipeline (`1,262 / 1,262` staged)**: Confirmed `torch==2.9.1+cu128` + `torchvision==0.24.1+cu128` (`CUDA 12.8`) active on `NVIDIA GeForce RTX 3050 Laptop GPU`. Ran `python -X utf8 reader/run_gpu_ocr.py --limit 1` (`2.25s`, peak CUDA tensor allocation `1,746,980,352` bytes / ~`1.63 GiB`, exact `0.7727` aspect ratio match, `2.95 GiB` free host RAM post-exit), `--limit 4` (`0.55–1.35s`/page, peak `1,714,785,792` bytes, `3.06 GiB` free RAM post-exit), and `--limit 16` (`peak 1,717,734,912` bytes, `4.34 GiB` free RAM post-exit, `3,962 MiB` free VRAM). Added solo-retry handling for rare multi-file export drops (`monogatari-27-0003.png`) and transient free-RAM waits in `reader/run_gpu_ocr.py`, and completed the entire **`1,262 / 1,262` (`100%`) OCR staging queue** (`954` non-empty, `0` remaining).
- **Library-scale CMap & wrong-kanji repairs (`0` suspect pages across all `67` volumes)**:
  - Fixed `reader/recover.py` (`reverse_cmap` fallback preserving glyphs whose `NFKC` expands length, such as `…`, `‥`, `Ⅻ`), extended `reader/repair_pdf_maps.py` (`Meiryo-Bold`, `MS-PMincho`, `MS-Gothic`, `MS-PGothic` incl. `﹅`, `Tahoma`, disambiguated vertical wave dash `Meiryo gid=9242 -> 〜`, and contour-verified correction of wrong valid-Unicode ToUnicode mappings), and updated `reader/repair_pdf_library.py` to base updates on existing live derivatives under `reader/pdf-recovery/`.
  - Eliminated `61` wrong CJK mappings in `monogatari-09` (e.g., `遈→道`, `婧→字`, `斌→日`, `宛→!`, `賽→l`; visually verified on pp. 51–52 crops), restored `125–372` missing `MS-Mincho` glyphs per volume across `monogatari-05..19` (`monogatari-15` repaired `960` entries across `30` font maps), and restored `Meiryo gid=9242` (`〜`) across `Bookworm` (`04–06`, `08`, `20–33`) and `Monogatari`.
  - Final 67-volume (`28,776`-page) live audit after all edits: `54` live derivatives, **`0` suspect volumes (`0` suspect pages, down from `6,601` pages across `52` volumes)**, and `source_checks.py` passed.
- **Verified OCR layer merges (`33` pages live)**: Visually verified `29` clean `Monogatari` chapter-title and colophon pages against rendered PNGs and merged them via `merge_pdf_ocr.py` (taking live derivatives as base, pixel-checked against originals): `monogatari-01` (`6`, `159`, `389`), `monogatari-02` (`6`, `304`), `monogatari-03` (`6`, `383`), `monogatari-04` (`6`, `587`), `monogatari-05` (`12`, `444`), `monogatari-06` (`12`, `430`), `monogatari-08` (`13`), `monogatari-09` (`14`), `monogatari-10` (`15`), `monogatari-11` (`14`), `monogatari-12` (`15`), `monogatari-13` (`14`), `monogatari-14` (`13`), `monogatari-15` (`12`), `monogatari-16` (`12`, `163`, `309`), `monogatari-17` (`12`), `monogatari-18` (`12`, `170`, `307`), and `monogatari-19` (`12`), alongside the earlier `Bookworm 01` (`344`, `358`) and `Bookworm 02` (`375`, `392`) merges. Remaining staged `Monogatari 20–34` / `Bookworm` image outputs (plus unproofread covers, maps, and dense colophons) remain staged in `ocr-queue/output` for selective review before merging.
- **Vertical pointer drag, ruby exclusion, and Edge/mobile verification**:
  - Updated `reader/web/pdfjs/web/reading-tools.js` so `capture()` strips inline furigana/emphasis-dot spans (`7.5pt`/`12.5px` adjacent to `15.0pt`/`25px` base prose in both `Bookworm` horizontal and `Monogatari` vertical layouts) while preserving standalone ruby selection, and updated the vertical single-glyph drag handler to support multi-character vertical spans (`……`, trailing spaces), small inter-glyph gaps, boundary `<span class="markedContent">` wrappers (`「`/`」`/`、`), and DOM-order multi-column vertical drags.
  - Verified in Microsoft Edge (`http://127.0.0.1:8765/`, server HTTP `200`):
    - `Monogatari 01` p.283 Night mode + bidirectional drag/clipboard: `それにしても、やっぱ、`, `そこまで杓子定規な奴でも` (ruby excluded), `「ん、ん」…「ん、ああ」` (inline bitmap `叱` on p.283 absent from selectable PDF text layer), and 4-column drag `単に、公平なのだ。...見事の一言である。`.
    - `Monogatari 09` pp.50–52 bidirectional centerline drag/clipboard: `委員長`, `まあ……`, `最後には道を訊いて`, `十字架`.
    - `Bookworm 01` p.11 horizontal ruby-excluding copy (`須麗乃は本が`), `Bookworm 02` pp.22–24 Night mode (`p.22`/`24` inverted prose, `p.23` illustration preserved) and zoomed drag (`蒸し器、鍋、`).
    - Touch emulation (`390x820` & `820x390` rotated): merged OCR copy (`第一話ひたぎクラブ`), `Add note` + reload persistence + `Export notes` JSON, `Find`, `Contents`, `Library` navigation, and `Copy & open AI` preserving `page=283` and `zoom=0.5` on return (`0` page errors).
    - Concurrent reader responsiveness during active GPU OCR: open `0.506–0.799s`, scroll+render `0.058–0.240s` across `Bookworm 02`, `Monogatari 09`, and `Monogatari 15`.
- **Android physical-device status**: Physical Android testing was removed from this run's plan per user request (`adb devices -l` showed only offline `emulator-5562`; desktop/touch-emulation checks passed, physical device hardware checks not run).


## Inline bitmap repair

- Published Monogatari 01 PDF p.283 from the existing derivative. Added invisible selectable `叱` at the bitmap position in content-stream order. Compared raster bytes at 1× and 2× against the previous derivative. Both matched exactly. Rollback copy is `reader/pdf-recovery/monogatari-01-before-bitmap.bak`.
- Edge desktop at 100% zoom and 1100×950 copied `ちゃんと叱って` with downward and upward mouse drags in both the scratch and published reader.
- A scan across the 67 currently served PDFs found the identical compressed 128×128 image on Monogatari 01 p.75, 02 p.490, 03 pp.65/374, 20 pp.68/171, 22 p.324, and 24 pp.148/168/419 in addition to the repaired p.283. These ten pages are pending context and clipboard checks before any additional repair.

### All ten matching pages published

- Monogatari 01 p.75, 02 p.490, 03 pp.65 and 374, 20 pp.68 and 171, 22 p.324, and 24 pp.148, 168 and 419 now have selectable `叱`.
- Raster bytes matched the prior derivatives at 1× and 2× on every changed page. Desktop Edge at 100% zoom copied `叱` with adjacent text from each page, with upward and downward mouse drags on both scratch and live copies. The reader normalized radical forms `⾶` and `⽣` to `飛` and `生` in the two affected selections.
- The six prior derivatives are saved as `monogatari-NN-before-bitmap-batch.bak`. All known matches of this exact bitmap are now covered.

### Small embedded image audit across 67 volumes

The scan grouped 43 small on-page images by decoded image digest into 30 groups. See `pdf-recovery/small-image-audit.json` and `pdf-recovery/small-images-0.png`. The scan uses a 4–30 PDF point bounding box and a page prefilter for image resources of 8–512 pixels on each axis. It does not measure general vertical reading order or find every form of raster text.

Published Monogatari 03 p.72 (`儚`) and Monogatari 21 p.40 (a different bitmap of `叱`). Both matched prior page pixels at 1× and 2×. Desktop Edge at 100% copied `人に儚いと` and `なと叱りつ` in both vertical drag directions before and after publication. Backups end in `-before-inline-audit.bak`.

Pending image groups include stylized dialogue on 04 p.168, compact symbols and numerals on 24 pp.235/415, 29 p.316, 31 p.247, 33 pp.272/314 and 34 p.128. Review context before encoding ambiguous artwork and typography.

### Embedded symbols and stylized dialogue reviewed

Published selectable text on Monogatari 04 p.168, 24 pp.235/415, 31 p.247, 33 pp.272/314, and 34 p.128. Pixel bytes matched the previous derivatives at 1× and 2× on all seven pages. Desktop Edge at 100% copied the repaired text in both vertical drag directions on scratch and live PDFs. Checked the full stylized line on 04 p.168 and all four degree values in order on 24 p.235. Backups end in `-before-symbols.bak`. On 29 p.316 the image is a drawn face after the dialogue. It has no exact text transcription and remains artwork. This closes the pending groups from the small-image audit. General vertical copy order still needs broader verification.

### Vertical reading order audit

- Ran `python -X utf8 reader/scan_vertical_order.py` against all 34 served Monogatari volumes (13,598 pages). The regular-prose geometry test qualified 12,910 pages and found zero upward glyph jumps within a column or rightward jumps between dense columns. The other 688 pages fall outside those heuristics. The test uses the PDF text layer's glyph coordinates. It does not independently recognize the text printed in the page image.
- Ran `python -X utf8 reader/check_vertical_clipboard.py` in desktop Edge at 85% zoom and a 1200×1160 viewport. On one page per volume, the clipboard matched five glyphs from the bottom of a right-hand column followed by five from the top of the next column to the left, on both drags. All 34 pages passed comparison after compatibility normalization and whitespace removal. See `pdf-recovery/vertical-clipboard-audit.json` for page IDs and actual strings.
- This run covers adjacent columns on a single page in the regular vertical layout. Cross-page selections and exceptional layouts still require targeted tests.

### Remaining-page review and cross-page selection

- Rendered the 688 queue entries into 15 labeled sheets under `pdf-recovery/remaining-contact-sheets/` and completed a thumbnail pass. The page ledger at `pdf-recovery/remaining-page-ledger.csv` maps every entry to its sheet and records extraction and staged OCR availability. Thumbnail review establishes layout and identifies conspicuous gaps. Individual captions, short prose, and mixed layouts still need detailed print-to-text checks.
- Confirmed that Monogatari 21 pp.7–14 are an eight-page raster-only prose insert. Existing staged OCR merges into `pdf-recovery/monogatari-21-story-scratch.pdf` with the merge tool's rendering check passing. Edge exposed the correct first prose column on scratch p.7. The OCR also extracts stray characters from the decoration on p.7. Verify each line, clean decorative false positives, and test drag endpoints before publishing the insert.
- Reproduced a vertical cross-page drag selecting nearly the whole following page. Fixed glyph hit detection through PDF.js selection overlays, allowed an adjacent text layer's vertical glyph to terminate a drag, and preserve a single newline at a page break. `python -X utf8 reader/check_cross_page_clipboard.py` passed in Edge for Monogatari 09 pp.50–51 and Bookworm 01 pp.11–12, with both drag directions and 1100 px and 390 px viewports at 45% zoom. Notes and Copy & open AI carried the same passage in all four cases. The assistant destination was intercepted locally. Scrolling into position before dragging was exercised. Selection with active scrolling during the drag and exceptional mixed boundaries are pending.
- The current PDF library home returned HTTP 200 in 3 ms. The historical /library.json endpoint timed out after 8 seconds. The active PDF library uses the server-rendered home instead of that endpoint.

### Monogatari 21 story insert published

PDF pages 7–14 now contain upright, selectable Japanese over the original printed glyphs. Reviewed the story against the rendered pages, removed decorative OCR artifacts, and restored the printed dash in the closing line. Reopened the published PDF in Edge and verified the opening phrase on each of the eight pages by dragging in both directions at 85% zoom. Reader Find returned 1/1 for これからするお話 on p.7 and highlighted the passage. The eight monochrome pages are now eligible for Night mode. The rollback copy is monogatari-21.before-story.bak.

Compared all 688 exceptional pages to their source PDFs at 1×. All 688 matched pixel-for-pixel. The eight story repairs also matched their previous live renderings at 2×. Live selectable character counts and comparison results are in remaining-page-ledger.csv. This establishes visual fidelity; character accuracy elsewhere on the 680 remaining pages still has separate review status.

### Proofed raster titles and publication notices

Published 53 image-only text pages across 17 Monogatari volumes. Compared chapter labels, titles and notices to enlarged source crops, corrected OCR misreads, and verified all 53 pages at 2× against their prior rendered pixels. Every page passed actual drag and clipboard comparison in Edge on both scratch and served copies at 90% zoom. The proofed strings are in pdf-recovery/titles-proofed.json. Recheck with python -X utf8 reader/check_reviewed_titles.py --live.

Confirmed 13 other pages were fully blank by rendering the full page and checking every grayscale pixel for white. Reconciled the ledger with all 688 queue IDs. It contains 61 published repairs including the earlier eight-page story, 13 closed blank pages, and 614 open reviews. The open reviews include 372 pages with text layers and 242 with no extractable text.

Cross-page drag with a 32-pixel wheel scroll while the mouse was held passed in Edge on Monogatari 09 pp.50–51 and Bookworm 01 pp.11–12, in both directions at 1100 px and 390 px widths. Notes and Copy & open AI matched. The assistant destination was intercepted locally. An initial horizontal test scrolled before selection had begun and copied nothing. Beginning the drag before the wheel input yielded the expected clipboard text. Reproduction is available via python -X utf8 reader/check_cross_page_clipboard.py --scroll. Exceptional mixed-layout boundaries remain open.
