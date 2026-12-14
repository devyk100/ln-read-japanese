"""Resume staged YomiToku OCR in short CUDA batches on Windows."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import time

import psutil
import pymupdf

QUEUE = Path(__file__).resolve().parent / "pdf-recovery" / "ocr-queue"
PYTHON = Path(os.environ["LOCALAPPDATA"]) / "ImmersionReader/yomitoku/Scripts/python.exe"
GIB = 1024 ** 3
WORKER = """
import sys, torch
if not torch.cuda.is_available():
    raise SystemExit("CUDA unavailable; queue stopped.")
torch.set_num_threads(1)
torch.cuda.set_per_process_memory_fraction(0.72)
print("CUDA device:", torch.cuda.get_device_name(), flush=True)
from yomitoku.cli.main import main
main()
peak = torch.cuda.max_memory_allocated()
print("Peak CUDA tensor allocation:", peak, flush=True)
if not peak:
    raise SystemExit("No CUDA computation recorded.")
"""


def readable(path):
    try:
        with pymupdf.open(path) as doc:
            return len(doc) == 1 and doc[0].rect.width > 0
    except (OSError, RuntimeError, ValueError):
        return False


def run_batch(images):
    with tempfile.TemporaryDirectory(dir=QUEUE) as temp:
        root = Path(temp)
        inputs, outputs = root / "input", root / "results"
        inputs.mkdir()
        for image in images:
            os.link(image, inputs / image.name)
        env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONUTF8="1")
        cmd = [str(PYTHON), "-c", WORKER, str(inputs), "-f", "pdf", "-d", "cuda", "-o", str(outputs)]
        with subprocess.Popen(cmd, env=env, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS) as child:
            process = psutil.Process(child.pid)
            while child.poll() is None:
                try:
                    ram = sum(p.memory_info().private for p in [process, *process.children(recursive=True)])
                except psutil.NoSuchProcess:
                    continue
                if ram > 7 * GIB or psutil.virtual_memory().available < 512 * 1024 ** 2:
                    for descendant in process.children(recursive=True):
                        descendant.kill()
                    child.kill()
                    raise RuntimeError("OCR stopped at host memory limit.")
                time.sleep(.5)
            if child.returncode:
                raise RuntimeError(f"OCR worker exited with code {child.returncode}.")
        for image in images:
            result = outputs / f"input_{image.stem}_p1.pdf"
            if readable(result):
                result.replace(QUEUE / "output" / result.name)
            else:
                print(f"Warning: missing OCR output for {image.name}; retrying solo", flush=True)
                solo = root / "solo"
                solo.mkdir(exist_ok=True)
                subprocess.run([str(PYTHON), "-c", WORKER, str(inputs / image.name), "-f", "pdf", "-d", "cuda", "-o", str(solo)],
                               env=env, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                solo_res = solo / f"input_{image.stem}_p1.pdf"
                if readable(solo_res):
                    solo_res.replace(QUEUE / "output" / solo_res.name)
                else:
                    raise RuntimeError(f"Missing or invalid OCR output for {image.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    images = sorted((QUEUE / "input").glob("*.png"), key=lambda p: (not p.name.startswith("monogatari"), p.name))
    pending = [p for p in images if not readable(QUEUE / "output" / f"input_{p.stem}_p1.pdf")]
    if args.limit is not None:
        pending = pending[:args.limit]
    for offset in range(0, len(pending), 4):
        batch = pending[offset:offset + 4]
        for attempt in range(4):
            while psutil.virtual_memory().available < 1.1 * GIB and attempt < 3:
                time.sleep(3)
            try:
                run_batch(batch)
                break
            except RuntimeError as err:
                if "host memory limit" in str(err) and attempt < 3:
                    print(f"Transient low free RAM; waiting 5s before retry ({attempt + 1}/3)...", flush=True)
                    time.sleep(5)
                    continue
                raise
        print("Staged", min(offset + 4, len(pending)), "of", len(pending), flush=True)
