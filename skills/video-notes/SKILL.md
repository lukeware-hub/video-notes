---
name: video-notes
description: Turn a YouTube video into a note with title, channel, date, duration, chapters, summary, full transcript and conclusion, as Markdown (.md), PDF, Word (.docx) and/or a Claude Doc. Uses the video's captions (manual first), or transcribes the audio locally with faster-whisper when there are none. Use when the user gives a YouTube link and asks for a transcript, notes, a summary, a PDF, a Word file, a doc or a Markdown file of the video ("transforma esse vídeo em markdown", "transforma esse vídeo em PDF", "transcreve esse vídeo", "resume esse vídeo do YouTube", "cria um doc desse vídeo"), even without naming this skill.
argument-hint: "<link do YouTube> [formatos: md pdf word doc] [pasta] [idioma: pt|en]"
---

# video-notes

Turn one YouTube video into a note. A script writes a Markdown skeleton (title, metadata, chapters, full transcript); you write the summary and the conclusion; then the note is delivered in the formats the user picked.

The scripts are in `scripts/`, in this skill's base directory. Always call them by their full path:

- `video_notes.py` writes the Markdown note.
- `render_note.py` turns a finished note into PDF or Word locally.
- `save_export.py` saves a file exported from Claude Docs.

## Arguments

When called as `/skill-video-notes:video-notes`, the text after the command follows this template (all parts after the link are optional, in any order):

```
<YouTube link> [formats: md pdf word doc] [folder] [language: pt|en]
```

Arguments given: `$ARGUMENTS`

The arguments are often dictated by voice, so read them loosely:

- **Link**: the first YouTube link or 11-character video id. Dictation may add spaces or drop `https://` ("youtu.be barra abc"); rebuild it, and if you cannot, ask for the link.
- **Formats**: `md`, `markdown`, `texto` → Markdown; `pdf` → PDF; `word`, `docx`, `doc x` → Word; `doc`, `docs`, `claude doc`, `documento` → Claude Doc. Accept them with or without "ponto"/"dot" and in any case.
- **Folder**: the word after `pasta`, `folder`, `em`, `salva em`, or any path (`notas/`, `docs/talks`).
- **Language**: `pt`, `português`, `portuguese` → `--lang pt`; `en`, `inglês`, `english` → `--lang en`.
- A word that fits none of these: ignore it, and mention it in one line of the report.
- No arguments: use what the user wrote in the conversation, and ask for the link if there is none.

Formats named here still go through step 1 (they are pre-selected as recommended); folder and language named here are used directly.

## Steps

1. **Ask the formats. Always**, even when the request or the arguments name one. Use AskUserQuestion, `multiSelect: true`, in the user's language:
   - `Markdown (.md)` — a text file.
   - `PDF` — a file to read, print or send.
   - `Word (.docx)` — a file to edit in Word or Google Docs.
   - `Claude Doc` — a living doc on claude.ai to edit, comment on and share (only when the Claude Docs tools exist in this session; otherwise leave it out and say why in one line).

   When the request or the arguments already name formats, list them first, each with "(Recomendado)" / "(Recommended)". Wait for the answer.

2. **Check the dependencies** (do not guess):

   ```
   python -c "import yt_dlp, youtube_transcript_api; print('ok')"
   ```

   Use `python3` where `python` does not exist. If it fails, tell the user and offer to run `pip install -U yt-dlp youtube-transcript-api`. Do not install without asking. For PDF without Claude Docs also check `import reportlab`; for Word check `import docx` (package `python-docx`). Same rule: offer, do not install without asking.

3. **Pick the output folder.** Use, in this order: the folder or file the user named (in the request or the arguments); the output folder set by the project's instructions (`CLAUDE.md`); otherwise the default `video-notes/` in the current directory. Do not ask when one of these applies. All files of one video go in the same folder with the same base name.

4. **Run the script:**

   ```
   python "<skill-dir>/scripts/video_notes.py" "<URL>" [--out-dir <folder> | -o <file.md>] [--lang pt|en] [--force]
   ```

   - `--lang` sets the headings: `pt` (Resumo / Texto completo / Conclusão, default) or `en` (Summary / Full text / Conclusion). Use the user's language.
   - The last line printed on stdout is the path of the note.
   - Captions: manual captions in pt, pt-BR or en first, then auto-generated ones in those languages, then any language.
   - With no captions, the script downloads the audio and transcribes it with faster-whisper (GPU if available, else CPU). This needs `pip install faster-whisper` and `ffmpeg` on `PATH`, and can take minutes on CPU. If faster-whisper is missing the script says so: offer to install it, do not install without asking.
   - `Error: ... already exists`: ask the user whether to overwrite (`--force`) or save under another name (`-o`).

5. **Read the note** the script wrote.

6. **Fill in the two placeholders** (`_(preencher)_` or `_(fill in)_`) with the Edit tool, based only on the full text:
   - **Summary**: an objective summary of what the video says, a few short paragraphs or a short list of the main points. No opinions, nothing that is not in the transcript.
   - **Conclusion**: follow the conclusion style below.
   Do not change the title, the metadata, the chapters, the full text or the reference.

   The note always ends with a `## Referência` / `## Reference` section that holds the video's link (title, channel, YouTube, date, URL). Never remove it, and keep it as the last section in every format.

7. **Deliver the formats picked in step 1.** The `.md` note is the source of every other format.

   - **Claude Doc**: load the `docs` skill (or the docs connector guide) and follow its rules. Create the doc named after the video title: title, byline, then one `pending` block per section of the note. Open it for the user, then fill one section per call, in order, copying the note's Markdown as it is (metadata bullets, chapters, summary, full text, conclusion, reference — the reference is the last section). For a very long full text, fill it in a few calls of some paragraphs each. Do not change the wording.
   - **PDF**:
     - If a Claude Doc of this note exists (made now), call the docs `export` tool with `format: "pdf"` and `paper: "a4"`. The result is large, so Claude Code saves it to a file and gives its path; then run
       `python "<skill-dir>/scripts/save_export.py" "<that result file>" -o "<note folder>/<note name>.pdf"`.
       If the result came back inline instead of as a saved file, do not retype the base64: use the local renderer below.
     - Otherwise, or if the export fails: `python "<skill-dir>/scripts/render_note.py" "<note.md>" --to pdf`.
   - **Word (.docx)**: `python "<skill-dir>/scripts/render_note.py" "<note.md>" --to docx`. (A docs `export` of a Word file is small and comes back inline, which cannot be saved safely.) If the user also has a Claude Doc, tell them the doc's own Export menu gives a Word file that looks like the doc.
   - **Markdown not picked**: keep the `.md` anyway (it is the source) and say so in one line.

8. **Report**: the path of each file, the Claude Doc link (once), and whether the text came from captions (manual or auto-generated) or from local transcription.

## Conclusion style

Pick the first that applies:

1. A style the user asked for in this conversation.
2. A style set by the project's instructions (`CLAUDE.md`, `AGENTS.md`), for example a devotional, Christ-centered conclusion that quotes the Bible in a set version.
3. Default: neutral. The key takeaways of the video and what the viewer can do with them, in a clear and direct tone, 1 to 2 short paragraphs.

## Failures

- **`Error: Video unavailable` / sign-in required / age restricted**: report the exact error and stop. Do not try to bypass it.
- **`Error: Could not extract a video id`**: the link is not a YouTube video link; ask for the right one.
- **Captions blocked (`RequestBlocked`, `IpBlocked`)**: the script already falls back to local transcription.
- **Docs export fails or is refused**: use `render_note.py` for that format and say so.
- **`python-docx` or `reportlab` missing**: offer `pip install python-docx` / `pip install reportlab`; do not install without asking.
- If the same step fails twice, report the error and ask the user how to proceed; do not loop.
