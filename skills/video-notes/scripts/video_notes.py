#!/usr/bin/env python3
"""Turn a YouTube video into a Markdown note: title, summary, full transcript, conclusion.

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
           "channel": "Canal", "placeholder": "_(preencher)_"},
    "en": {"summary": "Summary", "full_text": "Full text", "conclusion": "Conclusion",
           "channel": "Channel", "placeholder": "_(fill in)_"},
}

PREFERRED_LANGUAGES = ["pt", "pt-BR", "en"]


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


def fetch_transcript(video_id: str) -> list[dict]:
    """Fetch captions: preferred languages first, then any language the video has."""
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import NoTranscriptFound

    api = YouTubeTranscriptApi()
    try:
        return api.fetch(video_id, languages=PREFERRED_LANGUAGES).to_raw_data()
    except NoTranscriptFound:
        available = list(api.list(video_id))
        if not available:
            raise
        return available[0].fetch().to_raw_data()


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


def transcribe_audio(url: str, model_size: str = "small") -> list[dict]:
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
        try:
            model = WhisperModel(model_size, device="cuda", compute_type="float16")
            segments, _info = model.transcribe(mp3_path, language=None, vad_filter=True)
            return [{"text": segment.text} for segment in segments]
        except Exception as exc:  # no GPU, no CUDA libraries, out of memory...
            print(f"GPU transcription unavailable ({exc}); falling back to CPU...", file=sys.stderr)
            model = WhisperModel(model_size, device="cpu", compute_type="int8")
            segments, _info = model.transcribe(mp3_path, language=None, vad_filter=True)
            return [{"text": segment.text} for segment in segments]


def slugify(title: str) -> str:
    text = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:150].strip("-") or "video"


def build_markdown(info: dict, transcript: list[dict], url: str, lang: str = "pt") -> str:
    labels = HEADINGS[lang]
    title = info.get("title") or "Untitled"
    channel = info.get("uploader") or info.get("channel") or "Unknown"

    full_text = " ".join(entry["text"].replace("\n", " ").strip() for entry in transcript)
    full_text = re.sub(r"\s+", " ", full_text).strip()

    lines = [
        f"# {title}",
        "",
        f"- **URL:** {url}",
        f"- **{labels['channel']}:** {channel}",
        "",
        f"## {labels['summary']}",
        "",
        labels["placeholder"],
        "",
        f"## {labels['full_text']}",
        "",
        full_text,
        "",
        f"## {labels['conclusion']}",
        "",
        labels["placeholder"],
        "",
    ]
    return "\n".join(lines)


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
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    from youtube_transcript_api._errors import CouldNotRetrieveTranscript

    video_id = extract_video_id(args.url)
    print(f"Fetching metadata for {video_id}...", file=sys.stderr)
    info = fetch_metadata(args.url)

    print("Fetching transcript...", file=sys.stderr)
    try:
        transcript = fetch_transcript(video_id)
    except CouldNotRetrieveTranscript as exc:
        print(f"Captions unavailable ({type(exc).__name__}).", file=sys.stderr)
        transcript = transcribe_audio(args.url, args.whisper_model)

    markdown = build_markdown(info, transcript, args.url, args.lang)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(args.out_dir) / f"{slugify(info.get('title') or video_id)}.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
    print(f"Saved: {output_path}", file=sys.stderr)
    print(output_path)


if __name__ == "__main__":
    main()
