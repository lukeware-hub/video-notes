#!/usr/bin/env python3
"""Save a file exported from Claude Docs to disk.

The Claude Docs `export` tool returns the file inline as base64 inside its JSON result.
For a note with a full transcript that result is large, so Claude Code saves it to a
text file and gives its path. This script reads that file, decodes the bytes and writes
the real .pdf / .docx.
"""

import argparse
import base64
import json
import sys
from pathlib import Path


def load_export(text: str) -> dict:
    """Return the `data` object of an export result (the JSON may be wrapped in other text)."""
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object found in the export result")
    result, _end = json.JSONDecoder().raw_decode(text[start:])
    data = result.get("data", result)
    if "bytes_b64" not in data:
        raise ValueError("the export result has no file bytes (bytes_b64)")
    return data


def save_export(result_path: Path, output: Path) -> Path:
    data = load_export(Path(result_path).read_text(encoding="utf-8"))
    content = base64.b64decode(data["bytes_b64"])
    expected = data.get("bytes")
    if expected is not None and expected != len(content):
        raise ValueError(f"size mismatch: export says {expected} bytes, decoded {len(content)}")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(content)
    return output


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Save a Claude Docs export result as a file.")
    parser.add_argument("result", help="Text file holding the export tool's JSON result")
    parser.add_argument("-o", "--output", required=True, help="Path of the .pdf / .docx to write")
    args = parser.parse_args(argv)
    try:
        output = save_export(Path(args.result), Path(args.output))
    except (OSError, ValueError) as exc:
        sys.exit(f"Error: {exc}")
    print(f"Saved: {output}", file=sys.stderr)
    print(output)


if __name__ == "__main__":
    main()
