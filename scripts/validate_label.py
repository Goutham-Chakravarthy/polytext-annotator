#!/usr/bin/env python3
"""
Validate a PaddleOCR Label.txt file against strict dataset output rules:
  1. Valid UTF-8 encoding (no BOM recommended, LF line endings)
  2. Exactly one actual tab character (\\t) separating image path and JSON array
  3. Exact path match (optionally cross-checked against a metadata CSV relative_path column)
  4. One compact JSON array per line (no embedded line breaks)
  5. Illegible parity: transcription == "###" <==> illegibility == true

Usage:
  python scripts/validate_label.py Label.txt
  python scripts/validate_label.py Label.txt --metadata PhD_Dataset_Metadata.csv
  python scripts/validate_label.py Label.txt --prefix images/ --strict
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import unicodedata
from pathlib import Path


def load_metadata_paths(csv_path: Path, column: str) -> set[str]:
    paths: set[str] = set()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or column not in reader.fieldnames:
            raise ValueError(
                f"Column '{column}' not found in {csv_path}. "
                f"Available columns: {reader.fieldnames}"
            )
        for row in reader:
            val = (row.get(column) or "").strip().replace("\\", "/")
            if val:
                paths.add(val)
    return paths


def validate_file(
    label_path: Path,
    *,
    prefix: str | None = None,
    metadata_paths: set[str] | None = None,
) -> tuple[list[str], list[str], dict[str, int]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats = {"lines": 0, "boxes": 0, "illegible": 0, "empty": 0}

    raw_bytes = label_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        warnings.append("File starts with a UTF-8 BOM. Saving without BOM is recommended.")
        raw_bytes = raw_bytes[3:]

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"File is not valid UTF-8: {exc}"], warnings, stats

    if "\r\n" in text:
        warnings.append("File uses CRLF (Windows) line endings; LF (\\n) is preferred.")

    seen_paths: set[str] = set()

    for line_no, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            warnings.append(f"Line {line_no}: blank line.")
            continue

        stats["lines"] += 1
        if line.count("\t") != 1:
            errors.append(
                f"Line {line_no}: expected exactly 1 tab separator (\\t), found {line.count(chr(9))}."
            )
            continue

        img_path, json_part = line.split("\t", 1)
        if not img_path or img_path != img_path.strip():
            errors.append(f"Line {line_no}: invalid whitespace around path '{img_path}'.")
        if "\\" in img_path:
            warnings.append(f"Line {line_no}: path '{img_path}' uses backslashes; prefer forward slashes.")
        if prefix is not None and not img_path.startswith(prefix):
            warnings.append(f"Line {line_no}: path '{img_path}' does not start with '{prefix}'.")
        if img_path in seen_paths:
            errors.append(f"Line {line_no}: duplicate image path '{img_path}'.")
        seen_paths.add(img_path)

        if metadata_paths is not None and img_path not in metadata_paths:
            errors.append(f"Line {line_no}: '{img_path}' not found in metadata relative_path column.")

        if not (json_part.startswith("[") and json_part.endswith("]")):
            errors.append(f"Line {line_no}: JSON payload must be a single-line array '[...]'.")
            continue

        try:
            items = json.loads(json_part)
        except json.JSONDecodeError as exc:
            errors.append(f"Line {line_no}: invalid JSON ({exc}).")
            continue

        if not isinstance(items, list):
            errors.append(f"Line {line_no}: JSON payload must be a list.")
            continue

        for box_idx, item in enumerate(items, start=1):
            stats["boxes"] += 1
            if not isinstance(item, dict):
                errors.append(f"Line {line_no} box {box_idx}: entry must be a JSON object.")
                continue

            for key in ("transcription", "points", "illegibility"):
                if key not in item:
                    errors.append(f"Line {line_no} box {box_idx}: missing required key '{key}'.")

            transcription = item.get("transcription")
            illegibility = item.get("illegibility")
            points = item.get("points")

            if not isinstance(transcription, str):
                errors.append(f"Line {line_no} box {box_idx}: 'transcription' must be a string.")
            else:
                if "\n" in transcription or "\r" in transcription or "\t" in transcription:
                    errors.append(f"Line {line_no} box {box_idx}: transcription contains newline/tab.")
                if transcription != unicodedata.normalize("NFC", transcription):
                    warnings.append(f"Line {line_no} box {box_idx}: Kannada text is not NFC-normalized.")

            if not isinstance(illegibility, bool):
                errors.append(f"Line {line_no} box {box_idx}: 'illegibility' must be true or false.")

            if illegibility is True and transcription != "###":
                errors.append(
                    f"Line {line_no} box {box_idx}: illegibility=true requires transcription='###'."
                )
            elif transcription == "###" and illegibility is not True:
                errors.append(
                    f"Line {line_no} box {box_idx}: transcription='###' requires illegibility=true."
                )

            if illegibility is True:
                stats["illegible"] += 1
            elif isinstance(transcription, str) and not transcription.strip():
                stats["empty"] += 1
                warnings.append(f"Line {line_no} box {box_idx}: empty transcription.")

            if not isinstance(points, list) or len(points) < 4:
                errors.append(f"Line {line_no} box {box_idx}: 'points' must have at least 4 [x, y] pairs.")
            else:
                for pt in points:
                    if (
                        not isinstance(pt, list)
                        or len(pt) != 2
                        or not all(isinstance(v, (int, float)) for v in pt)
                    ):
                        errors.append(f"Line {line_no} box {box_idx}: invalid point {pt!r}.")
                        break

    return errors, warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate PaddleOCR Label.txt output.")
    parser.add_argument("label_file", type=Path, help="Path to Label.txt")
    parser.add_argument("--prefix", default=None, help="Expected path prefix (e.g. images/)")
    parser.add_argument("--metadata", type=Path, default=None, help="Optional metadata CSV path")
    parser.add_argument("--column", default="relative_path", help="CSV column name (default: relative_path)")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    args = parser.parse_args()

    if not args.label_file.exists():
        print(f"ERROR: File not found: {args.label_file}", file=sys.stderr)
        return 2

    metadata_paths = None
    if args.metadata is not None:
        metadata_paths = load_metadata_paths(args.metadata, args.column)

    errors, warnings, stats = validate_file(
        args.label_file,
        prefix=args.prefix,
        metadata_paths=metadata_paths,
    )

    print(
        f"Checked {args.label_file}: {stats['lines']} images, {stats['boxes']} boxes "
        f"({stats['illegible']} illegible, {stats['empty']} empty)"
    )

    for w in warnings:
        print(f"  WARN: {w}")
    for e in errors:
        print(f"  ERROR: {e}")

    if errors or (args.strict and warnings):
        print(f"FAILED ({len(errors)} error(s), {len(warnings)} warning(s))")
        return 1

    print("PASSED — all format checks succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
