# Rioplatense voice generator

<p>
  <a href="README.md"><img src="https://raw.githubusercontent.com/mauroemartinez/mauroemartinez/main/assets/lang/en-active.svg" alt="English" height="30"></a>
  <a href="README.es.md"><img src="https://raw.githubusercontent.com/mauroemartinez/mauroemartinez/main/assets/lang/es.svg" alt="Español" height="30"></a>
</p>

**Argentine voices that say “sherba”, not “hierba”, generated on an ordinary PC.**
By [GlobalAIze](https://www.globalaize.com). No per-minute fees, and your text never leaves your machine.

[![tests](https://github.com/mauroemartinez/generador-de-voces-rioplatenses/actions/workflows/ci.yml/badge.svg)](https://github.com/mauroemartinez/generador-de-voces-rioplatenses/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3572A5?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.14-ee4c2c?logo=pytorch&logoColor=white)
[![license: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)

[Listen](#listen) · [In plain words](#in-plain-words) · [How it works](#how-it-works) · [Install](#install) · [Usage](#usage) · [For scripts and AI agents](#for-scripts-and-ai-agents) · [Problems](#problems-we-ran-into) · [Limits](#limits) · [Credits](#credits)

![The model says la hierba when the accent is described and la sherba when it is shown](docs/preview-en.svg)

## In plain words

Open voice models speak Spanish, but usually with an accent from Spain or a neutral one. Asking for a “Buenos Aires accent” is not enough: the text says “vos” and the “ll” still comes from Madrid.

This program shows the model about ten seconds of an Argentine person speaking. With that, it:

1. **Generates** any text in that voice and accent.
2. **Measures** whether the accent came out right, by looking at sounds instead of words.
3. **Checks** that the audio says what the script asked for.
4. **Compares** each take with the original voice, to spot the ones that drifted away from it.

You can use speakers from an open corpus or **your own voice**, recorded on a phone.

## How it works

| Step | Tool | What it does |
|---|---|---|
| Reference | [OpenSLR 61](https://www.openslr.org/61/) or your recording | Provides the voice and the accent |
| Generate | [Qwen3-TTS 1.7B](https://github.com/QwenLM/Qwen3-TTS) | Listens to the reference and says the new text |
| Measure | [wav2vec2 phonemes](https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft) and librosa | Lists the sounds and computes pitch and pace |
| Check | [Whisper large-v3-turbo](https://github.com/SYSTRAN/faster-whisper) | Transcribes and compares with the script |
| Compare | The speaker encoder of Qwen3-TTS | Says how close each take is to the reference |

### What we tried

| Method | “La yerba” | Result |
|---|---|---|
| Describing the voice | `laʎeɾβa` | Accent from Spain |
| Showing an Argentine speaker | `laʃeɾβa` | Rioplatense accent in all 8 speakers tested |
| Averaging the identity of two speakers | `laʎeɾβa` in 2 of 4 blends | The accent is lost: it travels in the recording |

The program implements the second method, the one that worked.

### Listen

The [project page](https://mauroemartinez.github.io/generador-de-voces-rioplatenses/en.html) has the five voices with a player.

| Voice | Sample | Corpus speaker | `sh` | `y` |
|---|---|---|---|---|
| Victoria | [victoria.mp3](docs/muestras/victoria.mp3) | `arf_08784` | 2 | 0 |
| Julieta | [julieta.mp3](docs/muestras/julieta.mp3) | `arf_06136` | 2 | 0 |
| Clara | [clara.mp3](docs/muestras/clara.mp3) | `arf_03349` | 3 | 0 |
| Nicolás | [nicolas.mp3](docs/muestras/nicolas.mp3) | `arm_07049` | 2 | 0 |
| Santiago | [santiago.mp3](docs/muestras/santiago.mp3) | `arm_02484` | 2 | 0 |

`sh` counts how many times the recognizer heard the Rioplatense sound of “ya”, “llegó” or “yerba”. `y` counts the sound of “hierba”. Reproduce it with `python voces.py medir docs/muestras`.

These are synthetic voices. The names are made up: the corpus is anonymous. Nobody recorded these sentences.

## Install

You need Python 3.12, about 6 GB of free RAM and 8 GB of disk. No graphics card required. Tested on Windows 10 and 11.

```powershell
git clone https://github.com/mauroemartinez/generador-de-voces-rioplatenses.git
cd generador-de-voces-rioplatenses
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install torch==2.14.1 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
```

Without an NVIDIA card, replace `cu126` with `cpu` in the PyTorch address: the download is much smaller.

## Usage

The commands are in Spanish: `bajar` downloads, `hablantes` fetches speakers, `validar` validates, `generar` generates, `medir` measures, `revisar` checks the words and `parecido` compares the voice.

```powershell
python voces.py bajar                          # models, only once
python voces.py hablantes                      # 44 Argentine references
python voces.py validar ejemplos/lote.json     # checks the batch in a second
python voces.py generar ejemplos/lote.json     # audio in datos/salida/
python voces.py medir ejemplo                  # accent, pitch and pace
python voces.py revisar ejemplos/lote.json     # does it say what the script asked?
python voces.py parecido ejemplos/lote.json    # does it sound like the same person?
```

`medir` prints one line per audio. This is the line of one of the samples:

```
clara                6.9 s  226 Hz  variación 2.4  6.0 síl/s  sh 3  y 0  daledʒaʒeɣulaɾre…laʃeɾva…
```

`sh` counts Rioplatense sounds and `y` counts the “hierba” ones. A sentence with “ll” or “y” should give `sh` above zero. The line ends with what the recognizer heard: “la sherba” is right there.

`revisar` gives a percentage: how much of the transcription matches the script. `parecido` gives a number from -1 to 1, to decide what to listen to again. In our runs, 23 of 29 takes scored between 0.40 and 0.87 against their own reference, and takes compared with another speaker scored between 0.13 and 0.35. The number also moves with the sentence and its intonation, so compare seeds of the same sentence: the one that scores far below its siblings deserves a second listen.

Every command has its own help: `python voces.py generar --help`.

### With your own voice

Record 10 to 15 seconds somewhere quiet, speaking normally. Include words with “ll” and “y”, and a question.

```powershell
python voces.py agregar mivoz recording.m4a "Exactly what you said in the recording."
python voces.py listar                         # the voices you can already use
```

Your recording and the audio stay in `datos/`, which Git ignores. To use another folder, set `VOCES_DATOS`. To keep the models elsewhere, set `VOCES_MODELOS`. **If the voice belongs to someone else, ask for their permission.**

### The batch file

A JSON file with the voices and the sentences. `semilla` (seed) is optional: changing it gives another take of the same text.

```json
{
  "voces": {"narradora": "arf_09799", "yo": "mivoz"},
  "tareas": [
    {"voz": "narradora", "archivo": "demo/hola", "texto": "Ya llegó la respuesta."},
    {"voz": "yo", "archivo": "demo/yerba", "texto": "¿Vos querés que lleve la yerba?", "semilla": 7}
  ]
}
```

`validar` tells you before generating if a voice name is misspelled, a field is missing or two sentences would land in the same file. The full format is in [`lote.schema.json`](lote.schema.json).

Finished work is not repeated. If you change the text of a sentence that already has audio, `generar` warns you and leaves the file alone. `--rehacer` updates it.

### In another language

The model also speaks English, Chinese and other languages. Add `idioma` to the line:

```json
{"voz": "yo", "archivo": "demo/poema", "texto": "床前明月光，疑是地上霜。", "idioma": "Chinese", "solo_timbre": true}
```

The reference passes on its accent. With `solo_timbre`, the program copies the color of the voice and not the way of speaking: in Chinese it went from wrong sounds to a well-spoken verse. In English the Argentine accent stayed. What fixed it was a second reference from the same person, recorded in English.

### The two modes

The model ships in `bfloat16`, a number format that some processors handle natively and others have to emulate, which is much slower. `generar` checks the processor and picks one:

| Mode | For which processor | How it works | Measured |
|---|---|---|---|
| `directo` (direct) | With native `bfloat16`, such as a Ryzen 5 7600 | Uses the model as it ships | 4 s per second of audio |
| `bloques` (blocks) | Without it, such as an i7-1365U laptop | Converts each block of the model right before using it, without doubling memory | 16 s per second of audio in the middle case, between 9 and 28, over 90 takes |

To choose by hand, set `VOCES_MODO`:

```powershell
$env:VOCES_MODO = "bloques"
```

On a laptop, `$env:OMP_NUM_THREADS = 4` was faster than using every core. On Windows, the screen stays on while it generates, so the PC does not go to sleep.

## For scripts and AI agents

The program is built to be driven by another program, without reading the code:

- **`--json`** on every command: one object per line on stdout, with warnings kept apart.
- **Fixed exit codes:** 0 done, 1 a check did not pass, 2 the request was wrong, 3 unexpected failure.
- **`validar`** checks a batch in under a second, without loading models.
- **[`lote.schema.json`](lote.schema.json)** describes the batch for editors and validators.
- **`datos/salida/registro.jsonl`** records the text, voice and seed behind every take.

Every field, the waiting times and what to do on each error are in the [reference](docs/reference.md).

## Problems we ran into

- **The automatic check said everything was fine.** A transcriber writes “yerba” even when it sounds like “hierba”. That is why we measure sounds.
- **The model sometimes does not stop and keeps babbling.** The program caps the length and tries another seed, up to four times.
- **Several sentences together run into each other.** Generate one per file, try a few seeds and join them with a pause.
- **Some sentences cut off the last word, or started with a piece of another one.** `agregar` leaves half a second of silence at the end of the recording. If a sentence still ends abruptly, `generar` tries another seed and keeps the one that ends best.
- **Two sentences in the same voice sounded like two different people.** The model sometimes drifts away from the timbre. `parecido` compares each take with the reference recording, so you can pick the seed that stays closest.
- **We changed a text and the old audio stayed.** The program now records the text, voice and seed behind every take, and warns when they no longer match.
- **Someone who says “sho” came out saying “hierba”.** The chosen stretch had no words with “ll” or “y”. Another stretch from the same person fixed it.
- **Background noise is copied too.** Record somewhere quiet.
- **The reference carries its mood.** A surprised recording makes everything sound surprised.
- **Brands and acronyms** work better written the way they sound, and numbers written out in words.

## Limits

- It takes between 4 and 30 seconds per second of audio, depending on [the mode](#the-two-modes). Good for videos and demos, not for live conversation.
- The numbers help you discard takes. The last word belongs to someone who listens.
- The voice comparison was tried on 29 short takes of seven voices and was not checked against listening tests. Use it as a guide to rank seeds.
- There is no direct control over emotion.
- If you publish audio made with OpenSLR 61 speakers, include the [credits](#credits). With your own recording this does not apply.

## Tests

```powershell
pip install -r requirements-dev.txt
pytest -q
```

They run in seconds and need neither the models nor PyTorch: generation is tested with a stand-in model that returns hand-made takes. GitHub runs them on every change, on Windows and Linux.

## Structure

```
voces.py               the whole program
lote.schema.json       the batch format
ejemplos/lote.json     two sentences to try
tests/                 tests that run without models
docs/reference.md      reference for scripts and AI agents
docs/muestras/         five voices to listen to, CC BY-SA 4.0
docs/index.html        the project page, with en.html in English
requirements.txt       pinned dependencies
datos/                 models and audio, never uploaded
```

## Credits

Thanks to the volunteers in Buenos Aires who recorded the corpus, and to those who published it.

- **Corpus:** [Crowdsourced high-quality Argentinian Spanish speech data set, OpenSLR 61](https://www.openslr.org/61/). Copyright 2018, 2019 Google, Inc. Licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Paper:** Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://www.aclweb.org/anthology/2020.lrec-1.801), LREC 2020.
- **Changes:** the samples are new sentences, synthesized with Qwen3-TTS from those recordings, with adjusted loudness. Nicolás is slowed down by 8%.

The corpus authors are not involved in this project and do not endorse it.

If you use one of these voices, copy this next to your work:

> Voice synthesized from OpenSLR 61, © 2018, 2019 Google, Inc., CC BY-SA 4.0. https://www.openslr.org/61/ · https://creativecommons.org/licenses/by-sa/4.0/

## License

The code is under [Apache 2.0](LICENSE). The audio in `docs/muestras/` is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Models and recordings are downloaded from their source and have their own licenses.
