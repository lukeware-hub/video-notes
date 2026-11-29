# video-notes

A Claude Code plugin with one skill, `video-notes`: give it a YouTube link and it writes a note of the video, with the title, the channel, the date, the duration, the chapters, a summary, the full transcript and a conclusion. You get it as **Markdown (.md)**, **PDF**, **Word (.docx)** and/or a **Claude Doc**: Claude asks which ones every time.

```
Você: transforma esse vídeo em PDF: https://www.youtube.com/watch?v=...
Claude: Em quais formatos? [x] PDF (Recomendado)  [ ] Markdown  [ ] Word  [ ] Claude Doc
Claude: Saved: video-notes/Nome-do-Video.pdf (texto das legendas manuais do vídeo)
```

## What it does

1. **Asks which formats you want**: Markdown, PDF, Word, Claude Doc (one or several).
2. **Gets the text of the video.**
   - First it uses the video's captions: manual captions in pt, pt-BR or en first, then auto-generated ones in those languages, then any language the video has. This takes a few seconds.
   - If the video has no captions, or YouTube blocks the caption request, it downloads only the audio and transcribes it on your computer with [faster-whisper](https://github.com/SYSTRAN/faster-whisper). It uses your NVIDIA GPU if there is one, otherwise the CPU. Nothing is sent to an outside service.
3. **Writes the note** as a `.md` file, named after the video title (accents kept, punctuation removed). The transcript is split into paragraphs at pauses and at sentence ends.
4. **Claude reads the full text and fills in** the summary and the conclusion.
5. **Delivers the other formats** from that note:
   - **Claude Doc**: a living doc on claude.ai you can edit, comment on and share (needs the Claude Docs connector in your session).
   - **PDF**: exported from the Claude Doc when there is one, so it looks the same; otherwise made on your computer with `reportlab`.
   - **Word (.docx)**: made on your computer with `python-docx`.

The note looks like this:

```markdown
# Video title

- **URL:** https://www.youtube.com/watch?v=...
- **Canal:** Channel name
- **Data:** 2024-01-31
- **Duração:** 14:04
- **Fonte do texto:** legendas (pt-BR, manuais)

## Capítulos

- [0:00](https://www.youtube.com/watch?v=...&t=0s) Intro
- [2:56](https://www.youtube.com/watch?v=...&t=176s) Part two

## Resumo

An objective summary of what the video says.

## Texto completo

The whole transcript, in paragraphs, without timestamps.

## Conclusão

The key takeaways, in the style you chose (see below).

## Referência

- Video title — Channel name (YouTube, 2024-01-31): https://www.youtube.com/watch?v=...
```

Every note ends with the reference: the link to the video, in every format (Markdown, PDF, Word and Claude Doc). `Data`, `Duração` and `Capítulos` appear only when YouTube has them. Ask for the note in English and the headings come out as `Published`, `Duration`, `Text source`, `Chapters`, `Summary`, `Full text`, `Conclusion` and `Reference`.

### Where the note is saved

In this order:

1. The folder or file you name in the request ("save it in `docs/talks`").
2. The output folder your project's `CLAUDE.md` sets.
3. Otherwise `video-notes/` in the current directory.

### The conclusion style

By default the conclusion is neutral: the key takeaways of the video and what you can do with them. You can change it:

- **For one note**, just ask: "make the conclusion a list of action items", "write the conclusion for kids".
- **For a whole project**, write the rule in the project's `CLAUDE.md`. For example, a project of sermon notes can use:

  ```markdown
  - Every `## Conclusão` is Christ-centered: Christ at the center, emphasis on the grace, love and favor of God. Joyful, clear and motivating tone.
  - Every Bible quote uses the Almeida Corrigida Fiel (ACF) version.
  ```

## Requirements

| Tool | Needed for | Required? |
| --- | --- | --- |
| [Claude Code](https://docs.claude.com/en/docs/claude-code) | Runs the plugin | Yes |
| Python 3.10+ and pip | Runs the script | Yes |
| `yt-dlp` | Reads the video title and channel; downloads the audio when needed | Yes |
| `youtube-transcript-api` 1.0+ | Reads the captions | Yes |
| `faster-whisper` | Transcribes videos that have no captions | Only for videos without captions |
| `ffmpeg` | Converts the downloaded audio for faster-whisper | Only for videos without captions |
| `reportlab` | Makes the PDF on your computer | Only for PDF without a Claude Doc |
| `python-docx` | Makes the Word file | Only for Word |
| Claude Docs connector | Makes the Claude Doc and its PDF export | Only for Claude Doc |

Python and `ffmpeg` must be on your `PATH`. Open a new terminal after installing them so the `PATH` refreshes.

### Install the tools

**Windows** (PowerShell, with [winget](https://learn.microsoft.com/windows/package-manager/winget/)):

```powershell
winget install Python.Python.3.13
pip install -U yt-dlp youtube-transcript-api

# Optional, for videos without captions:
winget install Gyan.FFmpeg
pip install -U faster-whisper

# Optional, for PDF and Word files:
pip install -U reportlab python-docx
```

**macOS** (with [Homebrew](https://brew.sh)):

```bash
brew install python
python3 -m pip install -U yt-dlp youtube-transcript-api

# Optional, for videos without captions:
brew install ffmpeg
python3 -m pip install -U faster-whisper

# Optional, for PDF and Word files:
python3 -m pip install -U reportlab python-docx
```

**Linux** (Debian/Ubuntu; use your package manager on other distros):

```bash
sudo apt update
sudo apt install -y python3 python3-pip
python3 -m pip install -U yt-dlp youtube-transcript-api

# Optional, for videos without captions:
sudo apt install -y ffmpeg
python3 -m pip install -U faster-whisper

# Optional, for PDF and Word files:
python3 -m pip install -U reportlab python-docx
```

If your distro blocks `pip install` ("externally-managed-environment"), add `--user --break-system-packages`, or install inside a virtual environment.

### Check the install

```bash
python -c "import yt_dlp, youtube_transcript_api; print('ok')"
```

It must print `ok` (use `python3` on macOS and Linux). For the optional part, `ffmpeg -version` must print a version and `python -c "import faster_whisper"` must print nothing; for PDF and Word, `python -c "import reportlab, docx"` must print nothing.

The first transcription without captions downloads the faster-whisper `small` model (about 500 MB) once.

## Install the plugin

In a terminal:

```bash
claude plugin marketplace add lukeware-hub/video-notes
claude plugin install video-notes@video-notes
```

Or inside Claude Code:

```
/plugin marketplace add lukeware-hub/video-notes
/plugin install video-notes@video-notes
```

Restart Claude Code so the skill loads. Check it with `/plugin`: `video-notes` must be listed as enabled.

### Install it for everyone in a project

To have Claude Code offer the plugin to everyone who opens a project, add this to the project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "video-notes": {
      "source": { "source": "github", "repo": "lukeware-hub/video-notes" }
    }
  },
  "enabledPlugins": {
    "video-notes@video-notes": true
  }
}
```

### Update and remove

```bash
claude plugin marketplace update video-notes
claude plugin update video-notes@video-notes

claude plugin uninstall video-notes@video-notes
```

## Usage

Ask Claude Code in your own words, for example:

- "transforma esse vídeo em markdown: https://youtu.be/..."
- "transforma esse vídeo em PDF e Word: https://youtu.be/..."
- "cria um doc desse vídeo: https://youtu.be/..."
- "transcreve esse vídeo e salva em `notas/`: https://www.youtube.com/watch?v=..."
- "make English notes of this talk: https://www.youtube.com/watch?v=..."
- `/video-notes:video-notes https://www.youtube.com/watch?v=...` (calls the skill by name)

### The slash command template

When you type `/video-notes:video-notes`, Claude Code shows what comes after it:

```
/video-notes:video-notes <link do YouTube> [formatos: md pdf word doc] [pasta] [idioma: pt|en]
```

Only the link is required; the rest can come in any order, and is easy to dictate:

```
/video-notes:video-notes https://youtu.be/abc pdf word pasta notas
/video-notes:video-notes https://youtu.be/abc markdown inglês
```

Formats you name are pre-selected in the format question, which is always asked. Folder and language are used directly.

Links from `watch?v=`, `youtu.be`, `shorts`, `live` and `embed` all work. Claude always asks which formats you want before it starts.

### Run the script without Claude

The script also works by itself. It writes the note with the summary and conclusion still empty (`_(preencher)_`):

```bash
python skills/video-notes/scripts/video_notes.py "https://www.youtube.com/watch?v=..." --out-dir notes --lang en
```

| Option | What it does | Default |
| --- | --- | --- |
| `--out-dir <folder>` | Folder for the note | `video-notes` |
| `-o <file.md>` | Exact path of the note (overrides `--out-dir`) | |
| `--lang pt\|en` | Language of the headings | `pt` |
| `--whisper-model <name>` | faster-whisper model for videos without captions (`tiny`, `base`, `small`, `medium`, `large-v3`) | `small` |
| `--force` | Overwrite the note if it already exists (without it the script stops) | off |

Turn a finished note into PDF or Word, next to the note:

```bash
python skills/video-notes/scripts/render_note.py notes/Video-title.md --to pdf
python skills/video-notes/scripts/render_note.py notes/Video-title.md --to docx
```

| Option | What it does | Default |
| --- | --- | --- |
| `--to pdf\|docx` | Output format | required |
| `-o <file>` | Exact output path | next to the note |
| `--paper a4\|letter` | PDF paper size | `a4` |

`save_export.py` is used by Claude to save a PDF exported from a Claude Doc; you do not need to run it.

## Troubleshooting

- **`ModuleNotFoundError: No module named 'yt_dlp'`** (or `youtube_transcript_api`): install the required tools (see above) with the same `python` that Claude Code calls.
- **"This video has no captions, and local transcription needs faster-whisper"**: install `faster-whisper` and `ffmpeg`, or pick a video with captions.
- **`ffmpeg` not found / `Postprocessing` error**: install `ffmpeg` and check `ffmpeg -version` in a new terminal.
- **"Video unavailable" / "Sign in to confirm"**: update yt-dlp (`pip install -U yt-dlp`), because YouTube changes often. Private, members-only and age-restricted videos are not supported.
- **"... already exists. Use --force"**: a note with that name is already there. Ask Claude to overwrite it, or give another name.
- **"Word output needs python-docx"** / **"PDF output needs reportlab"**: `pip install python-docx` / `pip install reportlab`. On a very new Python where pip tries to build `lxml` and fails, use `pip install --only-binary :all: python-docx`.
- **No "Claude Doc" option**: the Claude Docs connector is not in your session. PDF and Word still work on your computer.
- **Transcription is slow**: without an NVIDIA GPU, faster-whisper runs on the CPU, which can take several minutes for a long video. Use `--whisper-model base` for speed or `medium` for accuracy.

## Development

```bash
pip install -U yt-dlp youtube-transcript-api reportlab python-docx pypdf pytest
python -m pytest -q
```

The tests cover link parsing, caption choice, paragraphs, metadata, file names, the note layout, the command line, the PDF/Word renderer and saving a Claude Docs export; they do not call YouTube or Claude Docs. The Word test is skipped when `python-docx` is not installed.

## License

[MIT](LICENSE)
