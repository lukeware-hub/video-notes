import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "video-notes" / "scripts" / "video_notes.py"
spec = importlib.util.spec_from_file_location("video_notes", SCRIPT)
video_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(video_notes)


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://www.youtube.com/watch?list=PL123&v=dQw4w9WgXcQ&t=42s",
    "https://youtu.be/dQw4w9WgXcQ?si=abc",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://www.youtube.com/live/dQw4w9WgXcQ?feature=share",
    "https://www.youtube.com/embed/dQw4w9WgXcQ",
    "dQw4w9WgXcQ",
])
def test_extract_video_id(url):
    assert video_notes.extract_video_id(url) == "dQw4w9WgXcQ"


def test_extract_video_id_rejects_garbage():
    with pytest.raises(ValueError):
        video_notes.extract_video_id("https://example.com/nothing-here")


def test_slugify_keeps_accents_and_drops_punctuation():
    assert video_notes.slugify("Fé, Graça & Amor: Cap. 10!") == "Fé-Graça-Amor-Cap-10"


def test_slugify_empty_title():
    assert video_notes.slugify("!!!") == "video"


def test_slugify_limits_length():
    assert len(video_notes.slugify("a" * 400)) == 150


def test_build_markdown_pt():
    info = {"title": "Meu Vídeo", "uploader": "Canal X"}
    transcript = [{"text": "olá\nmundo"}, {"text": "  tudo   bem "}]
    md = video_notes.build_markdown(info, transcript, "https://youtu.be/dQw4w9WgXcQ")
    assert md.splitlines()[0] == "# Meu Vídeo"
    assert "- **Canal:** Canal X" in md
    assert "## Resumo\n\n_(preencher)_" in md
    assert "## Texto completo\n\nolá mundo tudo bem\n" in md
    assert "## Conclusão\n\n_(preencher)_" in md


def test_build_markdown_en_and_fallbacks():
    md = video_notes.build_markdown({}, [{"text": "hi"}], "u", lang="en")
    assert md.startswith("# Untitled")
    assert "- **Channel:** Unknown" in md
    assert "## Summary\n\n_(fill in)_" in md
    assert "## Full text\n\nhi" in md
    assert "## Conclusion\n\n_(fill in)_" in md


def test_parse_args_defaults():
    args = video_notes.parse_args(["https://youtu.be/dQw4w9WgXcQ"])
    assert args.out_dir == "video-notes"
    assert args.output is None
    assert args.lang == "pt"
    assert args.whisper_model == "small"


def test_main_writes_note(tmp_path, monkeypatch):
    monkeypatch.setattr(video_notes, "fetch_metadata", lambda url: {"title": "Título A", "uploader": "C"})
    monkeypatch.setattr(video_notes, "fetch_transcript", lambda vid: [{"text": "texto"}])
    video_notes.main(["https://youtu.be/dQw4w9WgXcQ", "--out-dir", str(tmp_path / "notes")])
    note = tmp_path / "notes" / "Título-A.md"
    assert note.read_text(encoding="utf-8").startswith("# Título A")
