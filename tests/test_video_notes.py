import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "video-notes" / "scripts" / "video_notes.py"
spec = importlib.util.spec_from_file_location("video_notes", SCRIPT)
video_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(video_notes)

CAPTIONS = {"kind": "captions", "language": "pt", "generated": False}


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


# --- caption choice -----------------------------------------------------------

class FakeTranscript:
    def __init__(self, language_code, is_generated):
        self.language_code = language_code
        self.is_generated = is_generated


def codes(transcript):
    return (transcript.language_code, transcript.is_generated)


def test_pick_transcript_manual_beats_generated_same_language():
    options = [FakeTranscript("pt", True), FakeTranscript("pt", False)]
    assert codes(video_notes.pick_transcript(options)) == ("pt", False)


def test_pick_transcript_preferred_generated_beats_other_manual():
    options = [FakeTranscript("de", False), FakeTranscript("pt-BR", True)]
    assert codes(video_notes.pick_transcript(options)) == ("pt-BR", True)


def test_pick_transcript_portuguese_before_english():
    options = [FakeTranscript("en", False), FakeTranscript("pt-BR", False)]
    assert codes(video_notes.pick_transcript(options)) == ("pt-BR", False)


def test_pick_transcript_any_manual_before_any_generated():
    options = [FakeTranscript("fr", True), FakeTranscript("de", False)]
    assert codes(video_notes.pick_transcript(options)) == ("de", False)


def test_pick_transcript_empty():
    assert video_notes.pick_transcript([]) is None


# --- paragraphs ---------------------------------------------------------------

def test_to_paragraphs_splits_on_long_pause():
    entries = [
        {"text": "Primeira frase.", "start": 0.0, "duration": 2.0},
        {"text": "Ainda a primeira.", "start": 2.0, "duration": 2.0},
        {"text": "Depois da pausa.", "start": 10.0, "duration": 2.0},
    ]
    assert video_notes.to_paragraphs(entries) == [
        "Primeira frase. Ainda a primeira.",
        "Depois da pausa.",
    ]


def test_to_paragraphs_splits_long_text_at_sentence_end():
    entries = [{"text": "palavra " * 80 + "fim."}, {"text": "Outra parte."}]
    paragraphs = video_notes.to_paragraphs(entries)
    assert len(paragraphs) == 2
    assert paragraphs[0].endswith("fim.")
    assert paragraphs[1] == "Outra parte."


def test_to_paragraphs_hard_cap_without_punctuation():
    entries = [{"text": "palavra " * 40} for _ in range(10)]
    paragraphs = video_notes.to_paragraphs(entries)
    assert len(paragraphs) > 1
    assert all(len(p) <= video_notes.PARAGRAPH_MAX + 400 for p in paragraphs)


def test_to_paragraphs_cleans_whitespace_and_skips_empty():
    entries = [{"text": "olá\nmundo"}, {"text": "   "}, {"text": "  tudo   bem "}]
    assert video_notes.to_paragraphs(entries) == ["olá mundo tudo bem"]


# --- metadata helpers ---------------------------------------------------------

def test_format_duration():
    assert video_notes.format_duration(59) == "0:59"
    assert video_notes.format_duration(3725) == "1:02:05"
    assert video_notes.format_duration(None) is None


def test_format_date():
    assert video_notes.format_date("20240131") == "2024-01-31"
    assert video_notes.format_date(None) is None
    assert video_notes.format_date("bad") is None


def test_describe_source():
    assert video_notes.describe_source(CAPTIONS, "pt") == "legendas (pt, manuais)"
    auto = {"kind": "captions", "language": "en", "generated": True}
    assert video_notes.describe_source(auto, "en") == "captions (en, auto-generated)"
    whisper = {"kind": "whisper", "model": "small"}
    assert video_notes.describe_source(whisper, "pt") == "transcrição local (faster-whisper small)"


# --- markdown -----------------------------------------------------------------

def test_build_markdown_pt():
    info = {"title": "Meu Vídeo", "uploader": "Canal X", "upload_date": "20240131", "duration": 3725}
    transcript = [{"text": "olá\nmundo"}, {"text": "  tudo   bem "}]
    md = video_notes.build_markdown(info, transcript, "https://youtu.be/dQw4w9WgXcQ", source=CAPTIONS)
    assert md.splitlines()[0] == "# Meu Vídeo"
    assert "- **Canal:** Canal X" in md
    assert "- **Data:** 2024-01-31" in md
    assert "- **Duração:** 1:02:05" in md
    assert "- **Fonte do texto:** legendas (pt, manuais)" in md
    assert "## Resumo\n\n_(preencher)_" in md
    assert "## Texto completo\n\nolá mundo tudo bem\n" in md
    assert "## Conclusão\n\n_(preencher)_" in md
    assert "## Capítulos" not in md


def test_build_markdown_en_and_fallbacks():
    md = video_notes.build_markdown({}, [{"text": "hi"}], "u", lang="en")
    assert md.startswith("# Untitled")
    assert "- **Channel:** Unknown" in md
    assert "Published" not in md
    assert "Duration" not in md
    assert "Text source" not in md
    assert "## Summary\n\n_(fill in)_" in md
    assert "## Full text\n\nhi" in md
    assert "## Conclusion\n\n_(fill in)_" in md


def test_build_markdown_ends_with_reference_pt():
    info = {"title": "Meu Vídeo", "uploader": "Canal X", "upload_date": "20240131"}
    md = video_notes.build_markdown(info, [{"text": "x"}], "https://youtu.be/dQw4w9WgXcQ")
    assert md.endswith(
        "## Referência\n\n"
        "- Meu Vídeo — Canal X (YouTube, 2024-01-31): https://youtu.be/dQw4w9WgXcQ\n"
    )
    assert md.index("## Conclusão") < md.index("## Referência")


def test_build_markdown_ends_with_reference_en_without_date():
    md = video_notes.build_markdown({"title": "T"}, [{"text": "x"}], "u", lang="en")
    assert md.endswith("## Reference\n\n- T — Unknown (YouTube): u\n")


def test_build_markdown_paragraphs_separated_by_blank_line():
    transcript = [
        {"text": "Um.", "start": 0, "duration": 1},
        {"text": "Dois.", "start": 30, "duration": 1},
    ]
    md = video_notes.build_markdown({"title": "T"}, transcript, "u")
    assert "## Texto completo\n\nUm.\n\nDois.\n" in md


def test_build_markdown_chapters():
    info = {"title": "T", "chapters": [
        {"start_time": 0, "title": "Intro"},
        {"start_time": 95.4, "title": "Parte 2"},
    ]}
    md = video_notes.build_markdown(info, [{"text": "x"}], "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert "## Capítulos\n\n" in md
    assert "- [0:00](https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=0s) Intro" in md
    assert "- [1:35](https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=95s) Parte 2" in md
    assert md.index("## Capítulos") < md.index("## Resumo")


# --- CLI ----------------------------------------------------------------------

def test_parse_args_defaults():
    args = video_notes.parse_args(["https://youtu.be/dQw4w9WgXcQ"])
    assert args.out_dir == "video-notes"
    assert args.output is None
    assert args.lang == "pt"
    assert args.whisper_model == "small"
    assert args.force is False


@pytest.fixture
def fake_video(monkeypatch):
    monkeypatch.setattr(video_notes, "fetch_metadata", lambda url: {"title": "Título A", "uploader": "C"})
    monkeypatch.setattr(video_notes, "fetch_transcript", lambda vid: ([{"text": "texto"}], CAPTIONS))


def test_main_writes_note(tmp_path, fake_video):
    video_notes.main(["https://youtu.be/dQw4w9WgXcQ", "--out-dir", str(tmp_path / "notes")])
    note = tmp_path / "notes" / "Título-A.md"
    assert note.read_text(encoding="utf-8").startswith("# Título A")


def test_main_refuses_to_overwrite(tmp_path, fake_video):
    note = tmp_path / "n.md"
    note.write_text("old", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        video_notes.main(["https://youtu.be/dQw4w9WgXcQ", "-o", str(note)])
    assert "already exists" in str(exc.value.code)
    assert note.read_text(encoding="utf-8") == "old"


def test_main_force_overwrites(tmp_path, fake_video):
    note = tmp_path / "n.md"
    note.write_text("old", encoding="utf-8")
    video_notes.main(["https://youtu.be/dQw4w9WgXcQ", "-o", str(note), "--force"])
    assert note.read_text(encoding="utf-8").startswith("# Título A")


def test_main_friendly_error_on_bad_link():
    with pytest.raises(SystemExit) as exc:
        video_notes.main(["https://example.com/nothing"])
    assert str(exc.value.code).startswith("Error: Could not extract a video id")


def test_main_friendly_error_on_unavailable_video(monkeypatch):
    import yt_dlp

    def boom(url):
        raise yt_dlp.utils.DownloadError("ERROR: [youtube] x: Video unavailable")

    monkeypatch.setattr(video_notes, "fetch_metadata", boom)
    with pytest.raises(SystemExit) as exc:
        video_notes.main(["https://youtu.be/dQw4w9WgXcQ"])
    assert str(exc.value.code) == "Error: Video unavailable"
