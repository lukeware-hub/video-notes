# skill-video-notes

[English](README.md) | Português

Um plugin do Claude Code com uma skill, `video-notes`: você dá um link do YouTube e ela escreve uma nota do vídeo,
com título, canal, data, duração, capítulos, resumo, texto completo e conclusão. Você recebe em **Markdown (.md)**,
**PDF**, **Word (.docx)** e/ou **Claude Doc**. O Claude pergunta quais formatos toda vez.

```
Você: transforma esse vídeo em PDF: https://www.youtube.com/watch?v=...
Claude: Em quais formatos? [x] PDF (Recomendado)  [ ] Markdown  [ ] Word  [ ] Claude Doc
Claude: Saved: video-notes/Nome-do-Video.pdf (texto das legendas manuais do vídeo)
```

## Sumário

- [Como funciona](#como-funciona)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Como usar](#como-usar)
- [A nota](#a-nota)
- [Rodar o script sem o Claude](#rodar-o-script-sem-o-claude)
- [Atualizar e desinstalar](#atualizar-e-desinstalar)
- [Nome antigo: video-notes](#nome-antigo-video-notes)
- [Limites](#limites)
- [Problemas comuns](#problemas-comuns)
- [Privacidade e segurança](#privacidade-e-segurança)
- [Desenvolver e testar](#desenvolver-e-testar)
- [Licença](#licença)

## Como funciona

1. **Pergunta os formatos que você quer**: Markdown, PDF, Word, Claude Doc (um ou vários).
2. **Pega o texto do vídeo.**
   - Primeiro usa as legendas do vídeo: legendas manuais em pt, pt-BR ou en primeiro, depois as automáticas nesses
     idiomas, depois qualquer idioma que o vídeo tenha. Leva alguns segundos.
   - Se o vídeo não tem legendas, ou o YouTube bloqueia o pedido de legendas, ela baixa só o áudio e transcreve no
     seu computador com o [faster-whisper](https://github.com/SYSTRAN/faster-whisper). Usa a sua GPU NVIDIA se
     houver, senão a CPU. Nada é enviado para um serviço de fora.
3. **Escreve a nota** num arquivo `.md`, com o nome do título do vídeo (acentos mantidos, pontuação removida). O
   texto é dividido em parágrafos nas pausas e nos finais de frase.
4. **O Claude lê o texto completo e preenche** o resumo e a conclusão.
5. **Entrega os outros formatos** a partir dessa nota:
   - **Claude Doc**: um doc vivo no claude.ai que você pode editar, comentar e compartilhar (precisa do conector
     Claude Docs na sua sessão).
   - **PDF**: exportado do Claude Doc quando existe um, para ficar igual; senão feito no seu computador com
     `reportlab`.
   - **Word (.docx)**: feito no seu computador com `python-docx`.

### Onde a nota é salva

Nesta ordem:

1. A pasta ou o arquivo que você disser no pedido ("salva em `docs/talks`").
2. A pasta de saída que o `CLAUDE.md` do projeto define.
3. Senão, `video-notes/` na pasta atual.

## Requisitos

| Ferramenta | Para quê | Obrigatória? |
| --- | --- | --- |
| [Claude Code](https://docs.claude.com/en/docs/claude-code) | roda o plugin | Sim |
| Python 3.10+ e pip | roda o script | Sim |
| `yt-dlp` | lê o título e o canal do vídeo; baixa o áudio quando precisa | Sim |
| `youtube-transcript-api` 1.0+ | lê as legendas | Sim |
| `faster-whisper` | transcreve vídeos sem legendas | Só para vídeos sem legendas |
| `ffmpeg` | converte o áudio baixado para o faster-whisper | Só para vídeos sem legendas |
| `reportlab` | faz o PDF no seu computador | Só para PDF sem Claude Doc |
| `python-docx` | faz o arquivo Word | Só para Word |
| Conector Claude Docs | faz o Claude Doc e a exportação dele em PDF | Só para Claude Doc |

Python e `ffmpeg` precisam estar no `PATH`. Abra um terminal novo depois de instalar, para o `PATH` atualizar.

### Instalar as ferramentas

**Windows** (PowerShell, com [winget](https://learn.microsoft.com/windows/package-manager/winget/)):

```powershell
winget install Python.Python.3.13
pip install -U yt-dlp youtube-transcript-api

# Opcional, para vídeos sem legendas:
winget install Gyan.FFmpeg
pip install -U faster-whisper

# Opcional, para arquivos PDF e Word:
pip install -U reportlab python-docx
```

**macOS** (com [Homebrew](https://brew.sh)):

```bash
brew install python
python3 -m pip install -U yt-dlp youtube-transcript-api

# Opcional, para vídeos sem legendas:
brew install ffmpeg
python3 -m pip install -U faster-whisper

# Opcional, para arquivos PDF e Word:
python3 -m pip install -U reportlab python-docx
```

**Linux** (Debian/Ubuntu; use o gerenciador de pacotes das outras distros):

```bash
sudo apt update
sudo apt install -y python3 python3-pip
python3 -m pip install -U yt-dlp youtube-transcript-api

# Opcional, para vídeos sem legendas:
sudo apt install -y ffmpeg
python3 -m pip install -U faster-whisper

# Opcional, para arquivos PDF e Word:
python3 -m pip install -U reportlab python-docx
```

Se a sua distro bloquear o `pip install` ("externally-managed-environment"), acrescente
`--user --break-system-packages`, ou instale dentro de um ambiente virtual.

### Conferir as ferramentas

```bash
python -c "import yt_dlp, youtube_transcript_api; print('ok')"
```

Tem que imprimir `ok` (use `python3` no macOS e Linux). Para a parte opcional, `ffmpeg -version` tem que mostrar uma
versão e `python -c "import faster_whisper"` não pode imprimir nada; para PDF e Word,
`python -c "import reportlab, docx"` não pode imprimir nada.

A primeira transcrição sem legendas baixa uma vez o modelo `small` do faster-whisper (cerca de 500 MB).

## Instalação

**Opção A: dentro do Claude Code** (digite na caixa de mensagem):

```
/plugin marketplace add lukeware-hub/skill-video-notes
/plugin install skill-video-notes@skill-video-notes
```

**Opção B: pelo terminal:**

```
claude plugin marketplace add lukeware-hub/skill-video-notes
claude plugin install skill-video-notes@skill-video-notes
```

**Opção C: peça ao Claude.** Diga: "instala o plugin skill-video-notes do marketplace
lukeware-hub/skill-video-notes". O Claude roda os comandos da opção B.

Depois **abra uma sessão nova do Claude Code** (ou reinicie o app) para a skill carregar. Para conferir, rode
`claude plugin list`: deve aparecer `skill-video-notes@skill-video-notes`, ativo.

### Instalar para todos num projeto

Para o Claude Code oferecer o plugin a todos que abrirem um projeto, acrescente isto no `.claude/settings.json` do
projeto:

```json
{
  "extraKnownMarketplaces": {
    "skill-video-notes": {
      "source": { "source": "github", "repo": "lukeware-hub/skill-video-notes" }
    }
  },
  "enabledPlugins": {
    "skill-video-notes@skill-video-notes": true
  }
}
```

## Como usar

Peça ao Claude Code com as suas palavras. Exemplos:

| você pede | você recebe |
| --- | --- |
| "transforma esse vídeo em markdown: https://youtu.be/..." | uma nota `.md` |
| "transforma esse vídeo em PDF e Word: https://youtu.be/..." | a nota em PDF e Word |
| "cria um doc desse vídeo: https://youtu.be/..." | um Claude Doc |
| "transcreve esse vídeo e salva em `notas/`: https://www.youtube.com/watch?v=..." | a nota salva em `notas/` |
| "make English notes of this talk: https://www.youtube.com/watch?v=..." | uma nota com títulos em inglês |
| `/skill-video-notes:video-notes https://www.youtube.com/watch?v=...` | chama a skill pelo nome |

### O modelo do comando

Quando você digita `/skill-video-notes:video-notes`, o Claude Code mostra o que vem depois:

```
/skill-video-notes:video-notes <link do YouTube> [formatos: md pdf word doc] [pasta] [idioma: pt|en]
```

Só o link é obrigatório; o resto pode vir em qualquer ordem e é fácil de ditar:

```
/skill-video-notes:video-notes https://youtu.be/abc pdf word pasta notas
/skill-video-notes:video-notes https://youtu.be/abc markdown inglês
```

Os formatos que você disser já vêm marcados na pergunta de formatos, que é sempre feita. Pasta e idioma são usados
direto. Links de `watch?v=`, `youtu.be`, `shorts`, `live` e `embed` funcionam.

### O estilo da conclusão

Por padrão a conclusão é neutra: os pontos principais do vídeo e o que você pode fazer com eles. Dá para mudar:

- **Numa nota só**, é só pedir: "faz a conclusão como uma lista de ações", "escreve a conclusão para crianças".
- **Num projeto inteiro**, escreva a regra no `CLAUDE.md` do projeto. Por exemplo, um projeto de notas de pregação
  pode usar:

  ```markdown
  - Every `## Conclusão` is Christ-centered: Christ at the center, emphasis on the grace, love and favor of God. Joyful, clear and motivating tone.
  - Every Bible quote uses the Almeida Corrigida Fiel (ACF) version.
  ```

## A nota

```markdown
# Título do vídeo

- **URL:** https://www.youtube.com/watch?v=...
- **Canal:** Nome do canal
- **Data:** 2024-01-31
- **Duração:** 14:04
- **Fonte do texto:** legendas (pt-BR, manuais)

## Capítulos

- [0:00](https://www.youtube.com/watch?v=...&t=0s) Introdução
- [2:56](https://www.youtube.com/watch?v=...&t=176s) Parte dois

## Resumo

Um resumo objetivo do que o vídeo diz.

## Texto completo

A transcrição inteira, em parágrafos, sem horários.

## Conclusão

Os pontos principais, no estilo que você escolheu.

## Referência

- Título do vídeo — Nome do canal (YouTube, 2024-01-31): https://www.youtube.com/watch?v=...
```

Toda nota termina com a referência: o link do vídeo, em todos os formatos (Markdown, PDF, Word e Claude Doc).
`Data`, `Duração` e `Capítulos` só aparecem quando o YouTube tem esses dados. Peça a nota em inglês e os títulos saem
como `Published`, `Duration`, `Text source`, `Chapters`, `Summary`, `Full text`, `Conclusion` e `Reference`.

## Rodar o script sem o Claude

O script também funciona sozinho. Ele escreve a nota com o resumo e a conclusão ainda vazios (`_(preencher)_`):

```bash
python skills/video-notes/scripts/video_notes.py "https://www.youtube.com/watch?v=..." --out-dir notes --lang en
```

| Opção | O que faz | Padrão |
| --- | --- | --- |
| `--out-dir <pasta>` | pasta da nota | `video-notes` |
| `-o <arquivo.md>` | caminho exato da nota (vale mais que `--out-dir`) | |
| `--lang pt\|en` | idioma dos títulos | `pt` |
| `--whisper-model <nome>` | modelo do faster-whisper para vídeos sem legendas (`tiny`, `base`, `small`, `medium`, `large-v3`) | `small` |
| `--force` | sobrescreve a nota se ela já existir (sem isso o script para) | desligado |

Transformar uma nota pronta em PDF ou Word, ao lado da nota:

```bash
python skills/video-notes/scripts/render_note.py notes/Titulo-do-video.md --to pdf
python skills/video-notes/scripts/render_note.py notes/Titulo-do-video.md --to docx
```

| Opção | O que faz | Padrão |
| --- | --- | --- |
| `--to pdf\|docx` | formato de saída | obrigatório |
| `-o <arquivo>` | caminho exato da saída | ao lado da nota |
| `--paper a4\|letter` | tamanho do papel do PDF | `a4` |

O `save_export.py` é usado pelo Claude para salvar um PDF exportado de um Claude Doc; você não precisa rodar.

## Atualizar e desinstalar

Atualizar (depois abra uma sessão nova):

```
claude plugin marketplace update skill-video-notes
claude plugin update skill-video-notes@skill-video-notes
```

Desinstalar:

```
claude plugin uninstall skill-video-notes@skill-video-notes
claude plugin marketplace remove skill-video-notes
```

## Nome antigo: video-notes

Até a versão 0.2.1 este plugin se chamava `video-notes`. Se você instalou com esse nome, tire a instalação antiga e
instale de novo com os comandos acima:

```
claude plugin uninstall video-notes@video-notes
claude plugin marketplace remove video-notes
```

A skill é a mesma; só o nome do plugin mudou, então agora ela aparece como `skill-video-notes:video-notes`. Se você
tinha adicionado o plugin no `.claude/settings.json` de um projeto, use os nomes novos mostrados acima.

## Limites

- Vídeos privados, só para membros e com restrição de idade não são suportados.
- O YouTube muda sempre; um `yt-dlp` velho pode falhar ("Video unavailable", "Sign in to confirm").
- Sem GPU NVIDIA, o faster-whisper roda na CPU, o que pode levar vários minutos num vídeo longo.
- A opção Claude Doc precisa do conector Claude Docs na sua sessão. PDF e Word funcionam sem ele.

As [notas de release](https://github.com/lukeware-hub/skill-video-notes/releases) dizem o que mudou em cada versão.

## Problemas comuns

- **`ModuleNotFoundError: No module named 'yt_dlp'`** (ou `youtube_transcript_api`): instale as ferramentas
  obrigatórias (veja acima) com o mesmo `python` que o Claude Code chama.
- **"This video has no captions, and local transcription needs faster-whisper"**: instale `faster-whisper` e
  `ffmpeg`, ou escolha um vídeo com legendas.
- **`ffmpeg` não encontrado / erro de `Postprocessing`**: instale o `ffmpeg` e confira `ffmpeg -version` num
  terminal novo.
- **"Video unavailable" / "Sign in to confirm"**: atualize o yt-dlp (`pip install -U yt-dlp`), porque o YouTube muda
  sempre.
- **"... already exists. Use --force"**: já existe uma nota com esse nome. Peça ao Claude para sobrescrever, ou dê
  outro nome.
- **"Word output needs python-docx"** / **"PDF output needs reportlab"**: `pip install python-docx` /
  `pip install reportlab`. Num Python muito novo em que o pip tenta compilar o `lxml` e falha, use
  `pip install --only-binary :all: python-docx`.
- **Sem a opção "Claude Doc"**: o conector Claude Docs não está na sua sessão.
- **Transcrição lenta**: use `--whisper-model base` para ir mais rápido ou `medium` para ter mais precisão.

## Privacidade e segurança

- A transcrição sem legendas roda no seu computador. O áudio não é enviado para um serviço de fora.
- As legendas e os dados do vídeo são lidos do YouTube. A skill não tenta burlar login nem checagem de idade.
- A skill se oferece para instalar pacotes Python com `pip` e não instala sem perguntar.
- Um Claude Doc só é criado se você escolher esse formato.

## Desenvolver e testar

```bash
pip install -U yt-dlp youtube-transcript-api reportlab python-docx pypdf pytest
python -m pytest -q
claude plugin validate .
```

Os testes cobrem a leitura de links, a escolha de legendas, os parágrafos, os metadados, os nomes de arquivo, o
formato da nota, a linha de comando, o gerador de PDF/Word e o salvamento de uma exportação do Claude Docs; eles não
chamam o YouTube nem o Claude Docs. O teste de Word é pulado quando o `python-docx` não está instalado.

## Licença

[MIT](LICENSE)
