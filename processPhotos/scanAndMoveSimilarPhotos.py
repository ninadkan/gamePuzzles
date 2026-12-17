#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Organise Similar Photos
=======================
Scans ONE folder of photos, finds groups of visually similar pictures
(burst shots, near-duplicates, resized or re-saved copies) and moves the
extras into a child folder called "Similar photos".

How many photos stay in the folder for each group of similar photos:
      1-2 similar  ->  all kept (nothing moved)
      3-4 similar  ->  keep 1
      5-8 similar  ->  keep 2
     9-12 similar  ->  keep 3
      13+ similar  ->  keep 4
The photos kept are the best of each group: full resolution first, then the
sharpest. Everything else in the group is moved to "Similar photos".

Nothing is ever deleted. Every move is written to a log inside
"Similar photos", so a run can be reversed with --undo. Running the script
again on the same folder is safe: photos already in "Similar photos" still
count towards their group, so the kept photos are not thinned out twice.

Requirements: Python 3.8 or later and the free Pillow library
(the script offers to install Pillow if it is missing).
Optional: pillow-heif, to also read iPhone .HEIC photos
          (py -m pip install pillow-heif)

Examples (Windows - use "python3" instead of "py" on a Mac):
  py organise_similar_photos.py
        -> asks you to pick the folder in a window
  py organise_similar_photos.py "D:\\Photos\\Holiday"
  py organise_similar_photos.py "D:\\Photos\\Holiday" --preview
        -> report only, nothing is moved
  py organise_similar_photos.py "D:\\Photos\\Holiday" --strictness strict
        -> only near-identical photos count as similar (also: normal, loose)
  py organise_similar_photos.py "D:\\Photos\\Holiday" --undo
        -> puts every moved photo back where it was
"""

import argparse
import csv
import datetime as _dt
import importlib
import math
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

CHILD_FOLDER_NAME = "Similar photos"
LOG_NAME = "_similar_photos_log.csv"
PREVIEW_NAME = "Similar photos - preview.csv"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".bmp", ".gif",
                    ".tif", ".tiff", ".webp"}
HEIF_EXTENSIONS = {".heic", ".heif"}

# How close two photos must be to count as "similar".
#   phash / dhash : differences allowed out of 64 picture-fingerprint bits
#   colour        : average colour difference allowed (0-255 scale)
STRICTNESS = {
    "strict": {"phash": 8, "dhash": 12, "colour": 20},
    "normal": {"phash": 12, "dhash": 16, "colour": 30},
    "loose": {"phash": 16, "dhash": 20, "colour": 40},
}

LOG_FIELDS = ["when", "group", "similar_in_group", "keep_in_folder", "action",
              "file_name", "now_in", "width", "height", "sharpness", "note"]


def keep_count(group_size):
    """How many photos of a similar group stay in the main folder."""
    if group_size <= 2:
        return group_size
    if group_size <= 4:
        return 1
    if group_size <= 8:
        return 2
    if group_size <= 12:
        return 3
    return 4


# --------------------------------------------------------------------------
# Pillow (image library) loading
# --------------------------------------------------------------------------
Image = ImageOps = ImageFilter = ImageStat = None
HEIF_OK = False
RESAMPLE = None


def _import_pillow():
    global Image, ImageOps, ImageFilter, ImageStat, HEIF_OK, RESAMPLE
    from PIL import Image as _Image, ImageOps as _ImageOps
    from PIL import ImageFilter as _ImageFilter, ImageStat as _ImageStat
    Image, ImageOps, ImageFilter, ImageStat = _Image, _ImageOps, _ImageFilter, _ImageStat
    Image.MAX_IMAGE_PIXELS = None          # allow very large panoramas
    RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS
    try:
        import pillow_heif                  # optional HEIC support
        pillow_heif.register_heif_opener()
        HEIF_OK = True
    except Exception:
        HEIF_OK = False


def _ensure_imported():
    if Image is None:
        _import_pillow()


def ensure_pillow():
    try:
        _import_pillow()
        return True
    except ImportError:
        pass
    print("This script needs the free 'Pillow' image library, which is not installed.")
    try:
        answer = input("Install it now? [Y/n]: ").strip().lower()
    except EOFError:
        answer = "n"
    if answer not in ("", "y", "yes"):
        print("Install it with:   py -m pip install pillow   and run the script again.")
        return False
    cmd = [sys.executable, "-m", "pip", "install", "pillow"]
    if sys.prefix == getattr(sys, "base_prefix", sys.prefix):   # not in a virtual env
        cmd.insert(4, "--user")
    subprocess.call(cmd)
    try:
        import site
        importlib.reload(site)
        importlib.invalidate_caches()
        _import_pillow()
        return True
    except Exception:
        print("Pillow was installed. Please run the script again.")
        return False


# --------------------------------------------------------------------------
# Picture fingerprints
# --------------------------------------------------------------------------
_COS = [[math.cos((2 * x + 1) * u * math.pi / 64.0) for x in range(32)] for u in range(8)]

if hasattr(int, "bit_count"):
    def _popcount(x):
        return x.bit_count()
else:
    def _popcount(x):
        return bin(x).count("1")


def _phash(gray32):
    """Perceptual hash: low-frequency structure of the picture (64 bits)."""
    px = list(gray32.getdata())
    rows = []
    for y in range(32):
        row = px[y * 32:(y + 1) * 32]
        rows.append([sum(c * p for c, p in zip(_COS[u], row)) for u in range(8)])
    coeffs = []
    for v in range(8):
        cv = _COS[v]
        for u in range(8):
            coeffs.append(sum(cv[y] * rows[y][u] for y in range(32)))
    ordered = sorted(coeffs)
    median = (ordered[31] + ordered[32]) / 2.0
    bits = 0
    for c in coeffs:
        bits = (bits << 1) | (1 if c > median else 0)
    return bits


def _dhash(gray):
    """Difference hash: direction of brightness change across the picture (64 bits)."""
    small = gray.resize((9, 8), RESAMPLE)
    px = list(small.getdata())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (1 if px[y * 9 + x] > px[y * 9 + x + 1] else 0)
    return bits


def analyse_one(path_str):
    """Read one photo and return its fingerprints and quality measures."""
    _ensure_imported()
    warnings.simplefilter("ignore")
    try:
        with Image.open(path_str) as opened:
            width, height = opened.size
            try:
                opened.draft("RGB", (1024, 1024))      # fast reduced-size JPEG decode
            except Exception:
                pass
            img = ImageOps.exif_transpose(opened)      # honour camera rotation
            if img.mode in ("P", "LA", "PA") or (img.mode == "RGBA"):
                img = img.convert("RGBA")
                background = Image.new("RGBA", img.size, (255, 255, 255, 255))
                img = Image.alpha_composite(background, img)
            rgb = img.convert("RGB")
            rgb.thumbnail((512, 512), RESAMPLE)
        gray = rgb.convert("L")
        laplace = gray.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0],
                                                 scale=1, offset=128))
        sharpness = ImageStat.Stat(laplace).var[0]
        colour = list(rgb.resize((4, 4), RESAMPLE).tobytes())
        st = os.stat(path_str)
        return {
            "path": path_str,
            "width": width,
            "height": height,
            "pixels": width * height,
            "sharpness": round(sharpness, 1),
            "phash": _phash(gray.resize((32, 32), RESAMPLE)),
            "dhash": _dhash(gray),
            "colour": colour,
            "size_bytes": st.st_size,
            "error": None,
        }
    except Exception as exc:                            # unreadable / not really an image
        return {"path": path_str, "error": "{}: {}".format(type(exc).__name__, exc)}


def analyse_all(paths, workers):
    results = []
    total = len(paths)
    if total == 0:
        return results

    def progress(done):
        if done == total or done % 25 == 0:
            print("\r  Analysed {:,} of {:,} photos".format(done, total), end="", flush=True)

    if workers > 1 and total >= 40:
        try:
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(max_workers=workers) as pool:
                for i, res in enumerate(pool.map(analyse_one, paths, chunksize=8), 1):
                    results.append(res)
                    progress(i)
            print()
            return results
        except Exception:
            print("\r  (parallel processing not available here - continuing one photo at a time)")
            results = []
    for i, p in enumerate(paths, 1):
        results.append(analyse_one(p))
        progress(i)
    print()
    return results


# --------------------------------------------------------------------------
# Grouping
# --------------------------------------------------------------------------
def _colour_distance(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))


def find_groups(records, limits):
    n = len(records)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    def similar(i, j):
        a, b = records[i], records[j]
        return (_popcount(a["dhash"] ^ b["dhash"]) <= limits["dhash"]
                and _colour_distance(a["colour"], b["colour"]) <= limits["colour"])

    step = max(1, n // 20)
    try:
        import numpy as np
        arr = np.array([r["phash"] for r in records], dtype=np.uint64)
        lut = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)
        for i in range(n - 1):
            diff = np.bitwise_xor(arr[i + 1:], arr[i])
            dist = lut[diff.view(np.uint8)].reshape(-1, 8).sum(axis=1)
            for k in np.nonzero(dist <= limits["phash"])[0]:
                j = i + 1 + int(k)
                if similar(i, j):
                    union(i, j)
            if n > 2000 and i % step == 0:
                print("\r  Comparing photos... {:.0f}%".format(100.0 * i / n), end="", flush=True)
    except ImportError:
        hashes = [r["phash"] for r in records]
        limit = limits["phash"]
        for i in range(n - 1):
            hi = hashes[i]
            for j in range(i + 1, n):
                if _popcount(hi ^ hashes[j]) <= limit and similar(i, j):
                    union(i, j)
            if n > 1500 and i % step == 0:
                print("\r  Comparing photos... {:.0f}%".format(100.0 * i / n), end="", flush=True)
    if n > 1500:
        print("\r  Comparing photos... 100%")

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(records[i])
    result = [g for g in groups.values() if len(g) >= 2]
    result.sort(key=lambda g: min(Path(r["path"]).name.lower() for r in g))
    return result


def plan_group(group):
    """Decide which photos in the main folder stay and which move."""
    total = len(group)
    keep_n = keep_count(total)
    in_folder = [r for r in group if not r["in_child"]]
    best_px = max(r["pixels"] for r in in_folder) if in_folder else 0
    ranked = sorted(in_folder, key=lambda r: Path(r["path"]).name.lower())
    ranked.sort(key=lambda r: (r["pixels"] >= 0.8 * best_px, r["sharpness"],
                               r["pixels"], r["size_bytes"]), reverse=True)
    return keep_n, ranked[:keep_n], ranked[keep_n:]


# --------------------------------------------------------------------------
# File helpers
# --------------------------------------------------------------------------
def list_photos(folder):
    found, skipped_heif = [], 0
    try:
        entries = sorted(folder.iterdir(), key=lambda p: p.name.lower())
    except OSError as exc:
        print("Could not open the folder: {}".format(exc))
        return [], 0
    for p in entries:
        if not p.is_file() or p.name.startswith("."):
            continue
        ext = p.suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            found.append(p)
        elif ext in HEIF_EXTENSIONS:
            if HEIF_OK:
                found.append(p)
            else:
                skipped_heif += 1
    return found, skipped_heif


def unique_destination(folder, name):
    target = folder / name
    stem, suffix, n = Path(name).stem, Path(name).suffix, 2
    while target.exists():
        target = folder / "{} ({}){}".format(stem, n, suffix)
        n += 1
    return target


def open_log(child):
    log_path = child / LOG_NAME
    new_file = not log_path.exists()
    handle = open(log_path, "a", newline="", encoding="utf-8-sig" if new_file else "utf-8")
    writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS)
    if new_file:
        writer.writeheader()
    return handle, writer, log_path


def choose_folder_with_dialog():
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title="Choose the folder of photos to organise")
        root.destroy()
        return chosen or None
    except Exception:
        try:
            typed = input("Type or paste the full path of the photo folder: ").strip().strip('"')
        except EOFError:
            return None
        return typed or None


# --------------------------------------------------------------------------
# Undo
# --------------------------------------------------------------------------
def undo(folder):
    child = folder / CHILD_FOLDER_NAME
    log_path = child / LOG_NAME
    if not log_path.exists():
        print('Nothing to undo: no move log was found in "{}".'.format(child))
        return 1
    with open(log_path, newline="", encoding="utf-8-sig") as handle:
        rows = [r for r in csv.DictReader(handle) if r.get("action") == "moved"]
    print("Putting back {:,} photos...".format(len(rows)))
    restored, missing = 0, 0
    for row in reversed(rows):
        source = child / row["now_in"]
        if not source.exists():
            missing += 1
            continue
        target = unique_destination(folder, row["file_name"])
        shutil.move(str(source), str(target))
        restored += 1
    stamp = _dt.datetime.now().strftime("%Y-%m-%d %H%M%S")
    log_path.rename(child / "_similar_photos_log (undone {}).csv".format(stamp))
    print("Done. {:,} photos are back in the main folder.".format(restored))
    if missing:
        print("{:,} photos listed in the log were no longer in \"{}\" and were left as they are."
              .format(missing, CHILD_FOLDER_NAME))
    return 0


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass

    parser = argparse.ArgumentParser(
        description='Move extra similar photos into a "Similar photos" child folder.')
    parser.add_argument("folder", nargs="?", help="the folder of photos to organise")
    parser.add_argument("--preview", action="store_true",
                        help="report what would move, without moving anything")
    parser.add_argument("--strictness", choices=sorted(STRICTNESS), default="normal",
                        help="how alike photos must be to count as similar (default: normal)")
    parser.add_argument("--yes", action="store_true", help="move without asking for confirmation")
    parser.add_argument("--undo", action="store_true",
                        help="put back every photo moved by earlier runs")
    parser.add_argument("--workers", type=int,
                        default=max(1, min(8, (os.cpu_count() or 2) - 1)),
                        help="photos analysed in parallel (default: CPU cores - 1)")
    args = parser.parse_args()

    from_dialog = args.folder is None
    folder_text = args.folder or choose_folder_with_dialog()
    exit_code = 1
    try:
        if not folder_text:
            print("No folder chosen - nothing done.")
            return 1
        folder = Path(folder_text).expanduser().resolve()
        if not folder.is_dir():
            print('"{}" is not a folder.'.format(folder))
            return 1
        child = folder / CHILD_FOLDER_NAME
        if child.exists() and not child.is_dir():
            print('A file called "{}" is in the way of the child folder.'.format(CHILD_FOLDER_NAME))
            return 1

        if args.undo:
            exit_code = undo(folder)
            return exit_code

        if not ensure_pillow():
            return 1

        print('Scanning "{}"'.format(folder))
        photos, skipped_heif = list_photos(folder)
        already_moved = list_photos(child)[0] if child.is_dir() else []
        if skipped_heif:
            print("  Note: {:,} .HEIC photos were skipped. To include them run:  "
                  "py -m pip install pillow-heif".format(skipped_heif))
        if len(photos) < 3:
            print("  Fewer than 3 photos found - nothing to organise.")
            exit_code = 0
            return 0
        print("  {:,} photos found{}".format(
            len(photos), " (plus {:,} already in \"{}\")".format(len(already_moved), CHILD_FOLDER_NAME)
            if already_moved else ""))

        started = time.time()
        child_set = set(str(p) for p in already_moved)
        results = analyse_all([str(p) for p in photos] + [str(p) for p in already_moved], args.workers)
        unreadable = [r for r in results if r["error"] and r["path"] not in child_set]
        records = [r for r in results if not r["error"]]
        for r in records:
            r["in_child"] = r["path"] in child_set

        groups = find_groups(records, STRICTNESS[args.strictness])

        bands = {"3-4": [0, 1], "5-8": [0, 2], "9-12": [0, 3], "13+": [0, 4]}
        pairs, plans, to_move, already_done = 0, [], 0, 0
        for number, group in enumerate(groups, 1):
            keep_n, keep, move = plan_group(group)
            size = len(group)
            if size == 2:
                pairs += 1
            else:
                band = "3-4" if size <= 4 else "5-8" if size <= 8 else "9-12" if size <= 12 else "13+"
                bands[band][0] += 1
                if not move:
                    already_done += 1
            plans.append((number, size, keep_n, keep, move))
            to_move += len(move)

        print("  Finished analysing in {:.0f} seconds.\n".format(time.time() - started))
        print("Groups of similar photos found:")
        for band, (count, keep_n) in bands.items():
            print("  {:>5} similar photos : {:>4} groups  -> keep {} each".format(band, count, keep_n))
        print("  {:>5} similar photos : {:>4} pairs   -> both kept".format("2", pairs))
        if already_done:
            print("  ({:,} of these groups were already organised by an earlier run)".format(already_done))
        if unreadable:
            print("\n{:,} files could not be read as pictures and were left alone:".format(len(unreadable)))
            for r in unreadable[:10]:
                print("   - {}".format(Path(r["path"]).name))
            if len(unreadable) > 10:
                print("   ... and {:,} more".format(len(unreadable) - 10))

        print('\nPhotos to move into "{}": {:,}'.format(CHILD_FOLDER_NAME, to_move))
        if to_move == 0:
            print("Nothing needs moving.")
            exit_code = 0
            return 0

        now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def rows_for(number, size, keep_n, keep, move, action_for_move):
            for r, action in [(k, "kept") for k in keep] + [(m, action_for_move) for m in move]:
                yield {"when": now, "group": number, "similar_in_group": size,
                       "keep_in_folder": keep_n, "action": action,
                       "file_name": Path(r["path"]).name, "now_in": "",
                       "width": r["width"], "height": r["height"],
                       "sharpness": r["sharpness"], "note": ""}

        if args.preview:
            preview_path = folder / PREVIEW_NAME
            with open(preview_path, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS)
                writer.writeheader()
                for number, size, keep_n, keep, move in plans:
                    if move:
                        writer.writerows(rows_for(number, size, keep_n, keep, move, "would move"))
            print('Preview only - nothing was moved. Full list saved as:\n  {}'.format(preview_path))
            exit_code = 0
            return 0

        if not args.yes:
            try:
                answer = input('Move these {:,} photos into "{}" now? [y/N]: '.format(
                    to_move, child)).strip().lower()
            except EOFError:
                answer = "n"
            if answer not in ("y", "yes"):
                print("Nothing was moved.")
                exit_code = 0
                return 0

        child.mkdir(exist_ok=True)
        handle, writer, log_path = open_log(child)
        moved, failed = 0, 0
        try:
            for number, size, keep_n, keep, move in plans:
                if not move:
                    continue
                for row, r in zip(rows_for(number, size, keep_n, keep, [], ""), keep):
                    writer.writerow(row)
                for r in move:
                    source = Path(r["path"])
                    target = unique_destination(child, source.name)
                    row = next(rows_for(number, size, keep_n, [], [r], "moved"))
                    try:
                        shutil.move(str(source), str(target))
                        if not target.exists():
                            raise OSError("the move could not be confirmed")
                        row["now_in"] = target.name
                        moved += 1
                    except Exception as exc:
                        row["action"] = "not moved"
                        row["note"] = str(exc)
                        failed += 1
                    writer.writerow(row)
                    handle.flush()
        finally:
            handle.close()

        print('\nDone. {:,} photos moved into "{}".'.format(moved, child))
        if failed:
            print("{:,} photos could not be moved (see the log for the reason).".format(failed))
        print("A log of every move is saved as:\n  {}".format(log_path))
        print("To put everything back, run the script again with --undo")
        exit_code = 0
        return 0
    finally:
        if from_dialog:
            try:
                input("\nPress Enter to close...")
            except EOFError:
                pass


if __name__ == "__main__":
    sys.exit(main())

