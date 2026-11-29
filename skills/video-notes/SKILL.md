---
name: video-notes
description: Turn a YouTube video into a Markdown note with title, channel, summary, full transcript and conclusion. Uses the video's captions, or transcribes the audio locally with faster-whisper when there are none. Use when the user gives a YouTube link and asks for a transcript, notes, a summary or a Markdown file of the video ("transforma esse vídeo em markdown", "transcreve esse vídeo", "resume esse vídeo do YouTube"), even without naming this skill.
---

# video-notes

Turn one YouTube video into a Markdown note. A script writes the skeleton (title, channel, full transcript); you then write the summary and the conclusion.

The script is `scripts/video_notes.py`, in this skill's base directory. Always call it by its full path.

## Steps

1. **Check the dependencies** (do not guess):

   ```
   python -c "import yt_dlp, youtube_transcript_api; print('ok')"
   ```

   Use `python3` where `python` does not exist. If it fails, tell the user and offer to run `pip install -U yt-dlp youtube-transcript-api`. Do not install without asking.

2. **Pick the output.** Use, in this order: the folder or file the user named; the output folder set by the project's instructions (`CLAUDE.md`); otherwise the default `video-notes/` in the current directory. Do not ask when one of these applies.

3. **Run the script:**

   ```
   python "<skill-dir>/scripts/video_notes.py" "<URL>" [--out-dir <folder> | -o <file.md>] [--lang pt|en]
   ```

   - `--lang` sets the headings: `pt` (Resumo / Texto completo / Conclusão, default) or `en` (Summary / Full text / Conclusion). Use the user's language.
   - The last line printed on stdout is the path of the note.
   - Captions are taken in pt, pt-BR or en first, then in any language the video has.
   - With no captions, the script downloads the audio and transcribes it with faster-whisper (GPU if available, else CPU). This needs `pip install faster-whisper` and `ffmpeg` on `PATH`, and can take minutes on CPU. If faster-whisper is missing the script says so: offer to install it, do not install without asking.

4. **Read the note** the script wrote.

5. **Fill in the two placeholders** (`_(preencher)_` or `_(fill in)_`) with the Edit tool, based only on the full text:
   - **Summary**: an objective summary of what the video says, a few short paragraphs or a short list of the main points. No opinions, nothing that is not in the transcript.
   - **Conclusion**: follow the conclusion style below.
   Do not change the title, the metadata or the full text.

6. **Report** the path of the note, and say whether the text came from captions or from local transcription.

## Conclusion style

Pick the first that applies:

1. A style the user asked for in this conversation.
2. A style set by the project's instructions (`CLAUDE.md`, `AGENTS.md`), for example a devotional, Christ-centered conclusion that quotes the Bible in a set version.
3. Default: neutral. The key takeaways of the video and what the viewer can do with them, in a clear and direct tone, 1 to 2 short paragraphs.

## Failures

- **Video unavailable / sign-in required / age restricted**: report the exact error and stop. Do not try to bypass it.
- **"Could not extract a video id"**: the link is not a YouTube video link; ask for the right one.
- **Captions blocked (`RequestBlocked`, `IpBlocked`)**: the script already falls back to local transcription.
- If the same step fails twice, report the error and ask the user how to proceed; do not loop.
