import base64
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "video-notes" / "scripts" / "save_export.py"
spec = importlib.util.spec_from_file_location("save_export", SCRIPT)
save_export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(save_export)

PDF = b"%PDF-1.4 fake bytes"


def result_text(content=PDF, size=None, prefix=""):
    data = {"name": "n.pdf", "format": "pdf", "bytes": len(content) if size is None else size,
            "bytes_b64": base64.b64encode(content).decode()}
    return prefix + json.dumps({"verdict": "allow", "data": data, "frame": {"slug": "x"}})


def test_save_export_writes_bytes(tmp_path):
    src = tmp_path / "result.txt"
    src.write_text(result_text(), encoding="utf-8")
    out = save_export.save_export(src, tmp_path / "out" / "nota.pdf")
    assert out.read_bytes() == PDF


def test_save_export_accepts_wrapped_json(tmp_path):
    src = tmp_path / "result.txt"
    src.write_text(result_text(prefix="Tool result:\n"), encoding="utf-8")
    assert save_export.save_export(src, tmp_path / "a.pdf").read_bytes() == PDF


def test_save_export_size_mismatch(tmp_path):
    src = tmp_path / "result.txt"
    src.write_text(result_text(size=999), encoding="utf-8")
    with pytest.raises(ValueError, match="size mismatch"):
        save_export.save_export(src, tmp_path / "a.pdf")


def test_main_reports_missing_bytes(tmp_path):
    src = tmp_path / "result.txt"
    src.write_text(json.dumps({"data": {"name": "x"}}), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        save_export.main([str(src), "-o", str(tmp_path / "a.pdf")])
    assert "bytes_b64" in str(exc.value.code)
