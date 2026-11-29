#!/usr/bin/env python3
"""Turn a YouTube video into a Markdown note: title, metadata, summary, full transcript, conclusion.

The script writes the skeleton. The summary and the conclusion are left as
placeholders for Claude to fill in after reading the transcript.
"""

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

HEADINGS = {
    "pt": {"summary": "Resumo", "full_text": "Texto completo", "conclusion": "Conclusão",
           "channel": "Canal", "date": "Data", "duration": "Duração",
           "source": "Fonte do texto", "chapters": "Capítulos", "reference": "Referência", "placeholder": "_(preencher)_",
           "captions": "legendas", "manual": "manuais", "generated": "automáticas",
           "whisper": "transcrição local"},
    "en": {"summary": "Summary", "full_text": "Full text", "conclusion": "Conclusion",
           "channel": "Channel", "date": "Published", "duration": "Duration",
           "source": "Text source", "chapters": "Chapters", "reference": "Reference", "placeholder": "_(fill in)_",
           "captions": "captions", "manual": "manual", "generated": "auto-generated",
           "whisper": "local transcription"},
}

# Caption languages to try first, best first. A code also matches by its base ("pt-BR" -> "pt").
PREFERRED_LANGUAGES = ["pt", "pt-BR", "en"]

# Paragraph breaking for the full text.
PAUSE_SECONDS = 2.0      # a silence this long starts a new paragraph
PARAGRAPH_SOFT = 600     # past this length, break at the next sentence end
PARAGRAPH_MAX = 1200     # past this length, break anyway
SENTENCE_ENDS = (".", "!", "?", "…")


def extract_video_id(url: str) -> str:
    patterns = [
        r"youtu\.be/([0-9A-Za-z_-]{11})",
        r"[?&]v=([0-9A-Za-z_-]{11})",
        r"/(?:shorts|live|embed|v)/([0-9A-Za-z_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    if re.fullmatch(r"[0-9A-Za-z_-]{11}", url):
        return url
    raise ValueError(f"Could not extract a video id from: {url}")


def fetch_metadata(url: str) -> dict:
    import yt_dlp

    opts = {"quiet": True, "skip_download": True, "no_warnings": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def _language_rank(code: str):
    """Position of a caption language in PREFERRED_LANGUAGES, or None if not preferred."""
    base = code.split("-")[0]
    for index, preferred in enumerate(PREFERRED_LANGUAGES):
        if code == preferred or base == preferred.split("-")[0]:
            return index
    return None


def pick_transcript(transcripts):
    """Choose captions in this order: manual in a preferred language, auto-generated in a
    preferred language, manual in any language, auto-generated in any language."""
    def key(transcript):
        rank = _language_rank(transcript.language_code)
        return (rank is None, bool(transcript.is_generated), rank or 0)

    options = list(transcripts)
    return min(options, key=key) if options else None


def fetch_transcript(video_id: str) -> tuple[list[dict], dict]:
    """Fetch the best captions. Returns the entries and where they came from."""
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import NoTranscriptFound

    transcript = pick_transcript(YouTubeTranscriptApi().list(video_id))
    if transcript is None:
        raise NoTranscriptFound(video_id, PREFERRED_LANGUAGES, [])
    source = {"kind": "captions", "language": transcript.language_code,
              "generated": bool(transcript.is_generated)}
    return transcript.fetch().to_raw_data(), source


def _register_cuda_dlls() -> None:
    """Make pip-installed NVIDIA CUDA DLLs visible to ctranslate2 on Windows."""
    if not hasattr(os, "add_dll_directory"):
        return
    import glob
    import site

    roots = list(site.getsitepackages()) + [site.getusersitepackages()]
    for root in roots:
        for bin_dir in glob.glob(os.path.join(root, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(bin_dir)
            except OSError:
                pass
            # ctranslate2 loads cuBLAS/cuDNN lazily via LoadLibrary, which ignores
            # add_dll_directory, so PATH is what actually makes them resolvable.
            os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")


def transcribe_audio(url: str, model_size: str = "small") -> tuple[list[dict], dict]:
    """Fallback: download the audio and transcribe it locally with faster-whisper."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit(
            "This video has no captions, and local transcription needs faster-whisper.\n"
            "Install it with: pip install faster-whisper   (ffmpeg must also be on PATH)"
        )
    import yt_dlp

    _register_cuda_dlls()
    print("No captions available, downloading audio for local transcription...", file=sys.stderr)
    with tempfile.TemporaryDirectory() as tmpdir:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "format": "bestaudio/best",
            "outtmpl": str(Path(tmpdir) / "audio.%(ext)s"),
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])

        mp3_path = str(Path(tmpdir) / "audio.mp3")
        print(f"Transcribing audio (faster-whisper '{model_size}', this may take a while)...",
              file=sys.stderr)
        source = {"kind": "whisper", "model": model_size}
        try:
            return _whisper(WhisperModel(model_size, device="cuda", compute_type="float16"),
                            mp3_path), source
        except Exception as exc:  # no GPU, no CUDA libraries, out of memory...
            print(f"GPU transcription unavailable ({exc}); falling back to CPU...", file=sys.stderr)
            return _whisper(WhisperModel(model_size, device="cpu", compute_type="int8"),
                            mp3_path), source


def _whisper(model, audio_path: str) -> list[dict]:
    segments, _info = model.transcribe(audio_path, language=None, vad_filter=True)
    return [{"text": seg.text, "start": seg.start, "duration": seg.end - seg.start}
            for seg in segments]


def slugify(title: str) -> str:
    text = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:150].strip("-") or "video"


def _clean(text) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def to_paragraphs(entries: list[dict]) -> list[str]:
    """Join transcript entries into readable paragraphs.

    A new paragraph starts after a long pause (when entries carry timing), or once the
    current one is long: at the next sentence end past PARAGRAPH_SOFT characters, and
    unconditionally past PARAGRAPH_MAX.
    """
    paragraphs: list[str] = []
    current: list[str] = []
    length = 0
    previous_end = None

    for entry in entries:
        text = _clean(entry.get("text"))
        if not text:
            continue
        start = entry.get("start")
        if current and start is not None and previous_end is not None \
                and start - previous_end >= PAUSE_SECONDS:
            paragraphs.append(" ".join(current))
            current, length = [], 0
        current.append(text)
        length += len(text) + 1
        if start is not None:
            previous_end = start + (entry.get("duration") or 0)
        if length >= PARAGRAPH_MAX or (length >= PARAGRAPH_SOFT and text.endswith(SENTENCE_ENDS)):
            paragraphs.append(" ".join(current))
            current, length = [], 0
    if current:
        paragraphs.append(" ".join(current))
    return paragraphs


def format_duration(seconds):
    """Seconds to M:SS or H:MM:SS."""
    if seconds is None:
        return None
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def format_date(upload_date):
    """yt-dlp upload_date (YYYYMMDD) to YYYY-MM-DD."""
    if not upload_date or not re.fullmatch(r"\d{8}", str(upload_date)):
        return None
    d = str(upload_date)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def describe_source(source, lang: str = "pt"):
    """Human description of where the full text came from."""
    if not source:
        return None
    labels = HEADINGS[lang]
    if source.get("kind") == "whisper":
        return f"{labels['whisper']} (faster-whisper {source.get('model', '?')})"
    kind = labels["generated"] if source.get("generated") else labels["manual"]
    return f"{labels['captions']} ({source.get('language', '?')}, {kind})"


def _timestamp_link(url: str, seconds) -> str:
    try:
        base = f"https://www.youtube.com/watch?v={extract_video_id(url)}"
    except ValueError:
        base = url
    return f"{base}{'&' if '?' in base else '?'}t={int(seconds)}s"


def build_markdown(info: dict, transcript: list[dict], url: str, lang: str = "pt",
                   source=None) -> str:
    labels = HEADINGS[lang]
    title = info.get("title") or "Untitled"
    channel = info.get("uploader") or info.get("channel") or "Unknown"

    lines = [
        f"# {title}",
        "",
        f"- **URL:** {url}",
        f"- **{labels['channel']}:** {channel}",
    ]
    for key, value in (("date", format_date(info.get("upload_date"))),
                       ("duration", format_duration(info.get("duration"))),
                       ("source", describe_source(source, lang))):
        if value:
            lines.append(f"- **{labels[key]}:** {value}")
    lines.append("")

    chapters = info.get("chapters") or []
    if chapters:
        lines += [f"## {labels['chapters']}", ""]
        for chapter in chapters:
            start = chapter.get("start_time") or 0
            link = _timestamp_link(url, start)
            lines.append(f"- [{format_duration(start)}]({link}) {_clean(chapter.get('title'))}")
        lines.append("")

    lines += [
        f"## {labels['summary']}",
        "",
        labels["placeholder"],
        "",
        f"## {labels['full_text']}",
        "",
        "\n\n".join(to_paragraphs(transcript)),
        "",
        f"## {labels['conclusion']}",
        "",
        labels["placeholder"],
        "",
        f"## {labels['reference']}",
        "",
        f"- {reference_line(info, url)}",
        "",
    ]
    return "\n".join(lines)


def reference_line(info: dict, url: str) -> str:
    """'Title — Channel (YouTube, YYYY-MM-DD): URL', the source of the note."""
    title = info.get("title") or "Untitled"
    channel = info.get("uploader") or info.get("channel") or "Unknown"
    date = format_date(info.get("upload_date"))
    where = f"YouTube, {date}" if date else "YouTube"
    return f"{title} — {channel} ({where}): {url}"


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Turn a YouTube video into a Markdown note.")
    parser.add_argument("url", help="YouTube video URL (or the 11-character video id)")
    parser.add_argument("--out-dir", default="video-notes",
                        help="Folder for the note (default: ./video-notes)")
    parser.add_argument("-o", "--output", help="Exact output .md path (overrides --out-dir)")
    parser.add_argument("--lang", choices=sorted(HEADINGS), default="pt",
                        help="Language of the headings (default: pt)")
    parser.add_argument("--whisper-model", default="small",
                        help="faster-whisper model for videos without captions (default: small)")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite the note if it already exists")
    return parser.parse_args(argv)


def _download_error_message(exc: Exception) -> str:
    """'ERROR: [youtube] abc: Video unavailable' -> 'Video unavailable'."""
    message = re.sub(r"^ERROR:\s*", "", str(exc).strip())
    return re.sub(r"^\[[^\]]+\]\s*[^:\s]+:\s*", "", message)


def main(argv=None) -> None:
    args = parse_args(argv)
    try:
        _run(args)
    except ValueError as exc:
        sys.exit(f"Error: {exc}")
    except Exception as exc:
        if type(exc).__name__ in ("DownloadError", "ExtractorError"):  # raised by yt-dlp
            sys.exit(f"Error: {_download_error_message(exc)}")
        raise


def _run(args: argparse.Namespace) -> None:
    video_id = extract_video_id(args.url)
    from youtube_transcript_api._errors import CouldNotRetrieveTranscript

    print(f"Fetching metadata for {video_id}...", file=sys.stderr)
    info = fetch_metadata(args.url)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(args.out_dir) / f"{slugify(info.get('title') or video_id)}.md"
    if output_path.exists() and not args.force:
        sys.exit(f"Error: {output_path} already exists. Use --force to overwrite it, "
                 "or -o to pick another file.")

    print("Fetching transcript...", file=sys.stderr)
    try:
        transcript, source = fetch_transcript(video_id)
    except CouldNotRetrieveTranscript as exc:
        print(f"Captions unavailable ({type(exc).__name__}).", file=sys.stderr)
        transcript, source = transcribe_audio(args.url, args.whisper_model)

    markdown = build_markdown(info, transcript, args.url, args.lang, source)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
    print(f"Saved: {output_path}", file=sys.stderr)
    print(output_path)


if __name__ == "__main__":
    main()
