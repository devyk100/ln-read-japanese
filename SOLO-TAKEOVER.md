# Single-agent takeover — Android PDF reader

Either Sol or Hydrogen owns the reader, PDF inspection, GPU recovery and verification for this run. The user explicitly wants one agent. Work in the current folder. Read this before the older split-role instructions. Use the original light novels, original page sequence and illustrations. The user wants fast selection, personal notes and asking their own AI on Android, with no generated meanings in the reader.

## Immediate state, December 10

- The prior CPU YomiToku process reached **40.69 GiB private memory** and Windows failed to load PyMuPDF. The worker and reader exited. CPU priority/affinity alone did not protect the machine. I restarted only the reader on port 8765. All 126 staged OCR PDFs opened as single-page PDFs. There are 1,262 input candidates. Staged output is separate from live searchable text.
- The RTX 3050 Laptop has 4 GiB VRAM. NVIDIA driver 610.91 reported 3,962 MiB free at the check. Initially the isolated environment had torch 2.15.0+cpu. A CUDA torch 2.9.1+cu128 and torchvision 0.24.1+cu128 install was downloading a 2.86 GB wheel when this handoff was written. In this chat the install session was 13903. Recheck the environment and running pip processes before starting another installer. GPU inference has **not yet been demonstrated**.
- Reader URL is http://127.0.0.1:8765/. If offline, run `python reader/serve.py --port 8765` from the workspace. Keep one canonical server. No need to start another reader or re-extract the corpus.

## First job — prove CUDA works safely

In PowerShell from the workspace:

```powershell
$ocrPython = "$env:LOCALAPPDATA/ImmersionReader/yomitoku/Scripts/python.exe"
& $ocrPython -c "import torch,torchvision; print(torch.__version__,torchvision.__version__,torch.version.cuda,torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CUDA unavailable')"
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader
```

If the installation has actually failed, inspect the pip error. The original command was:

```powershell
& $ocrPython -m pip install --no-deps --index-url https://download.pytorch.org/whl/cu128 'torch==2.9.1+cu128' 'torchvision==0.24.1+cu128'
```

After the CUDA check passes, use the **regular workspace Python** to launch `python reader/run_gpu_ocr.py --limit 1`. The supervisor runs YomiToku with its own interpreter and explicit CUDA device, prints measured peak CUDA tensor allocation, checks its result and atomically stages it. Verify nonzero GPU allocation, actual Japanese output, page dimensions and host memory. Then run `python reader/run_gpu_ocr.py --limit 4`; confirm memory returns after the worker exits and reader scrolling remains responsive. Only then run `python reader/run_gpu_ocr.py` for the remaining queue. It skips readable staged outputs, prioritizes Monogatari and recycles the CUDA worker every four images. The 72% VRAM allocator cap, 7 GiB process-tree host-memory watchdog and low-free-RAM stop are safeguards, not measured guarantees. Inspect runtime behavior. On OOM or incompatible packages fix the GPU pilot first. Avoid relaunching the previous unrestricted directory-wide CPU job.

## Verify text before publication

- Original PDFs stay read-only. The live server prefers `reader/pdf-recovery/<volume-id>.pdf`. Preserve any existing font repairs and verified OCR by taking the **current live derivative** as the base for another change. Use a distinct candidate, then validate and replace atomically. Do not rerun a blanket font-repair publish over a newer OCR derivative.
- Earlier inventory: 67 books, 28,776 pages. Font repairs were published in 46 volumes. OCR was visually verified and added separately for Bookworm 01 pp.344/358 and Bookworm 02 pp.375/392. Maps, title art and ruby are difficult; non-empty OCR can still be wrong. Empty OCR on an illustration alone can be correct. Use original source crops, gesture selection and the clipboard to establish fidelity. Record page numbers, text mismatches, unresolved cases, and tested devices in reader/STATUS.md.
- `reader/pdf-recovery/original-text-audit.json` lists structural findings. `image-page-inspection.pdf` contains 131 contact sheets. `ocr-queue/input` and `output` are resumable candidates. `merge_pdf_ocr.py` accepts reviewed layers for pages with no native text and checks geometry and rendering. Pages with partial native text need region-level deduplication and alignment, not a blanket second layer.
- Confirm previous regressions: on Monogatari 01 p.283 drag through the printed それにしても、やっぱ、. On Monogatari 09 p.50 drag down and up through 委員長. The latter used to copy 妻員長, and centerline dragging used to yield an empty selection. Check multiple columns, ruby, short kana and similar-looking kanji against independently rendered source crops. A successful text extraction or screenshot alone is insufficient.

## Android and appearance

- Mobile is primary. The live UI has custom navigation, search, page previews, notes, and a local selection menu. In touch emulation **Copy & open AI** copied それにしても、やっぱ and kept the reader on p.283 after returning from a test assistant tab. The destination was intercepted locally. Test the physical Android clipboard, long-press selection handles, real share targets, cancel/return, page/zoom retention, rotation and scrolling. Fix the fallback if clipboard access fails. Actual share targets depend on installed apps.
- Google platform-tools are installed under `%LOCALAPPDATA%/ImmersionReader/platform-tools`. `adb devices -l` showed no attached device. With an authorized Android device connected over USB, `reader/Open Android reader.cmd` checks the server, runs adb reverse, and opens the loopback reader URL on Android. No public Wi-Fi exposure is needed. Physical testing still needs the user's device. Don't describe emulation as physical verification.
- The latest visual inspection found Monogatari 01 p.283 stayed white in Night because a single printed glyph is an embedded bitmap. The text-page index now recognizes that verified glyph and includes short Japanese text pages. 27,253 pages are eligible. Bookworm 02 p.22 is prose; p.23 is an illustration and stays in original colors. The rebuilt index includes Monogatari 01 p.283; recheck its actual browser screenshot after hard reload. Inspect mixed placements, drawing-only text, image-only pages and night mode in both series. Conserve mobile canvas memory and keep expensive verification off the interactive path.
