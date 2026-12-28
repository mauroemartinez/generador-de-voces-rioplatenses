# Reference for scripts and AI agents

Everything needed to drive `voces.py` without reading its source: commands, inputs, outputs, exit codes, files, timing and what to do when something fails. The [README](../README.md) presents the project to people. This page is the contract.

Commands and JSON keys are in Spanish, like the program. Each one is explained here.

## At a glance

| | |
|---|---|
| What it does | Clones a voice from about ten seconds of audio and says new text with that voice and accent. Then checks the result three ways: accent, words and timbre. |
| Where it runs | On the local CPU. No API keys and no account. After the first downloads it needs no network. |
| Entry point | `python voces.py ORDEN ...`. One file, Python 3.12. |
| Input | A JSON batch: named voices plus one sentence per task. Schema in [`lote.schema.json`](../lote.schema.json). |
| Output | One WAV per task, 24 kHz mono, under `datos/salida/`. |
| Speed | Slow by design: 4 to 30 seconds of computing for each second of audio. A ten-sentence batch takes minutes. |
| Machine output | With `--json`, stdout carries one JSON object per line and nothing else. Progress and warnings go to stderr. |
| Exit codes | `0` done · `1` a check did not pass · `2` the request was wrong · `3` unexpected failure |

## The usual run

```powershell
python voces.py bajar                      # once: three models, about 7 GB
python voces.py hablantes                  # once: 44 reference voices from OpenSLR 61
python voces.py listar --json              # which voices can go in a batch
python voces.py validar lote.json --json   # check the batch: no models loaded, under a second
python voces.py generar lote.json --json   # the slow step
python voces.py medir lote.json --json     # accent word by word, pitch and pace of each take
python voces.py revisar lote.json --json   # words: transcribe each take and compare with its text
python voces.py parecido lote.json --json  # timbre: how close each take is to its reference voice
```

Five things that save time:

1. **Run `validar` first.** `generar` loads a 4 GB model before the first sentence. `validar` catches a wrong voice name or a missing field in under a second.
2. **Run one `generar` at a time.** Two at once need twice the memory and both crawl.
3. **`generar` resumes.** It skips every task whose WAV already exists. After an interruption, run the same command again.
4. **Silence is normal.** The program prints one line when each take is done. A sentence of four seconds can take a minute and a half on a laptop. See [Timing](#timing-and-resources) before deciding it hung.
5. **For another take, change the seed and the file name.** Add a task with a new `archivo` and another `semilla`, then compare the takes with `medir`, `revisar` and `parecido`.

## The batch

```json
{
  "$schema": "../lote.schema.json",
  "voces": {"narradora": "arf_09799", "yo": "mivoz"},
  "tareas": [
    {"voz": "narradora", "archivo": "demo/hola", "texto": "Ya llegó la respuesta."},
    {"voz": "yo", "archivo": "demo/yerba", "texto": "¿Vos querés que lleve la yerba?", "semilla": 7},
    {"voz": "yo", "archivo": "demo/poema", "texto": "床前明月光，疑是地上霜。", "idioma": "Chinese", "solo_timbre": true}
  ]
}
```

`voces` gives each voice a name of your choice and points it to a speaker: one from the corpus, such as `arf_09799`, or one added with `agregar`. `tareas` is the list of audios to make.

| Key | Type | Required | Default | Meaning |
|---|---|---|---|---|
| `voz` | string | yes | | One of the names defined in `voces`. |
| `archivo` | string | yes | | Where the audio goes inside `datos/salida/`, without extension. Use `/` for subfolders. No `..`, no absolute paths, none of `\ : * ? " < > \|`. Unique in the batch, ignoring case. |
| `texto` | string | yes | | What to say. One sentence works best. |
| `semilla` | integer, 0 or more | no | `5` | Seed. A different seed gives a different take of the same text. |
| `idioma` | string | no | `Spanish` | Language of the text. One of `Spanish`, `English`, `Chinese`, `Portuguese`, `French`, `Italian`, `German`, `Japanese`, `Korean`, `Russian`, written exactly like that. |
| `solo_timbre` | boolean | no | `false` | With `true`, copies the colour of the voice and not the way the reference speaks. Use it to make a voice speak another language without carrying its accent. |

Unknown keys are ignored with a warning. The top-level `$schema` key is optional and lets an editor check the file as you type.

Tested here: `Spanish` at length, `English` and `Chinese` in a handful of sentences. The other languages are the ones the model lists and have not been tried in this project.

**How a task becomes an audio.** The program tries up to four seeds: `semilla`, `semilla + 1`, `semilla + 2`, `semilla + 3`. It stops at the first take that closes the sentence and ends cleanly. If a take runs to the length limit, the model did not stop talking and that take is discarded. If the last 40 ms are louder than 24 dB below the voice, the last word was cut: the program tries the next seed and keeps the take with the cleanest ending. If all four ran to the limit, the task ends as `sin_resultado` and no file is written.

## Voices

| Kind | Name | How to get it |
|---|---|---|
| Corpus | `arf_…` for women, `arm_…` for men | `python voces.py hablantes` builds 44 reference recordings from [OpenSLR 61](https://www.openslr.org/61/). It downloads three or four sentences per speaker, not the whole 1.8 GB corpus. |
| Your own | Any single word | `python voces.py agregar NOMBRE GRABACION "TEXTO"`. A recording of 10 to 15 seconds from a phone is enough (m4a, mp3, ogg, wav). `TEXTO` must be exactly what the recording says. |

A good reference has words with “ll” and “y”, a question, a quiet room and a normal speaking tone. The model copies everything in it: accent, mood and background noise.

## Commands

Every command that reports results accepts `--json` and `--help`. `python voces.py --version` prints the version.

### `bajar`

`python voces.py bajar` downloads the three models, each pinned to a commit: the voice model (4.3 GB), the phoneme recognizer (1.2 GB) and the transcriber (1.6 GB). They go to `datos/modelos/`, or to the folder in `VOCES_MODELOS`. Needs network. Safe to run again: it only fetches what is missing.

### `hablantes`

`python voces.py hablantes` writes one reference per corpus speaker to `datos/salida/ref61/` and their texts to `datos/hablantes.json`. Needs network.

### `agregar`

`python voces.py agregar mivoz grabacion.m4a "Exactamente lo que dije."` converts the recording to 24 kHz mono, trims the silence, leaves half a second of silence at the end and registers the voice in `datos/propias.json`. Prints the length in seconds and a note when it falls outside 6 to 20 seconds. Exits with `2` if the name is not a single word, the name belongs to a corpus speaker, the file is missing or not audio, or the recording is silent or shorter than one second.

### `listar`

`python voces.py listar --json` prints one object per voice:

```json
{"hablante": "arf_09799", "origen": "corpus", "genero": "mujer", "segundos": 10.6, "texto": "…"}
```

`origen` is `corpus` or `propia`. `genero` is `mujer`, `hombre` or `null` for your own voices. `segundos` is the length of the reference, or `null` if its WAV is missing. `texto` is what the reference says.

### `validar`

`python voces.py validar lote.json --json` checks the batch and the voices it needs, without loading any model. One object:

```json
{"lote": "lote.json", "valido": true, "tareas": 3, "errores": [], "avisos": [], "pendientes": 3, "hechas": 0, "cambiadas": 0, "audio_estimado_s": 6.8}
```

`errores` block generation. `avisos` do not: unknown keys, numbers written as digits, three or more sentences in one task, voices that no task uses. `pendientes`, `hechas`, `cambiadas` and `audio_estimado_s` appear only when the batch is valid. `audio_estimado_s` is the audio still to generate, at 14 characters per second. Exits with `0` if valid, `1` if not, `2` if the file does not exist.

### `generar`

`python voces.py generar lote.json --json` prints one object per task, in batch order, as each one finishes:

```json
{"archivo": "demo/hola", "ruta": "/home/ana/voces/datos/salida/demo/hola.wav", "estado": "generada", "segundos": 1.36, "semilla_usada": 5, "intentos": 1, "final_db": -83.4, "computo_s": 52, "memoria_mb": 5720}
```

| `estado` | Meaning |
|---|---|
| `generada` | New audio written. Comes with `segundos` (length), `semilla_usada` (the seed that made the take kept), `intentos` (seeds tried), `final_db` (how the ending sounds, see [below](#reading-the-numbers)), `computo_s` (seconds it took) and `memoria_mb` (the most memory the program got to use so far, in MB; `null` if the system does not tell). |
| `ya_estaba` | The WAV existed and matches the batch. Nothing done. |
| `cambiada` | The WAV existed, but it was made with a different text, voice, language or seed. Left untouched. Run again with `--rehacer` to replace it. |
| `sin_resultado` | Four seeds, none usable. Change the text or the voice. |

`ruta` is absolute and uses forward slashes on every system. On stderr: the mode (`modo directo` or `modo bloques`), one line per finished take and a final count. Exits with `0` when every task ended as `generada` or `ya_estaba`, `1` if any ended as `cambiada` or `sin_resultado`, `2` if the batch is invalid or the models are missing. With an invalid batch nothing is loaded.

`--rehacer` regenerates only the tasks in state `cambiada`. To force a new take of an unchanged task, delete its WAV.

### `medir`

Three forms:

```powershell
python voces.py medir lote.json --json                                              # each take, with the accent checked against its own text
python voces.py medir demo/yerba.wav --texto "¿Vos querés que lleve la yerba?" --json   # audios or folders against one text
python voces.py medir demo --json                                                   # audios or folders, with no text to compare
```

It accepts audios (wav, mp3, flac) or folders, searched recursively. A path that does not exist is looked up inside `datos/salida/`, so `medir demo` works. One object per audio. These two are real: the same sentence in the same voice, copying the whole reference and copying only its timbre. The audios are [`victoria-completa.mp3`](comparacion/victoria-completa.mp3) and [`victoria-timbre.mp3`](comparacion/victoria-timbre.mp3).

```json
{"archivo": "victoria-completa", "ruta": "/home/ana/voces/docs/comparacion/victoria-completa.mp3", "segundos": 1.47, "tono_hz": 221.2, "variacion_st": 2.66, "silabas_s": 6.79, "sh": 2, "y": 0, "esperados": 2, "rioplatenses": 2, "sitios": [{"palabra": "lleve", "sonido": "ʃ", "rioplatense": true, "dudoso": false}, {"palabra": "yerba", "sonido": "ʃ", "rioplatense": true, "dudoso": false}], "fonemas": "bokedekeʃevileaʃerba"}
{"archivo": "victoria-timbre", "ruta": "/home/ana/voces/docs/comparacion/victoria-timbre.mp3", "segundos": 1.76, "tono_hz": 231.6, "variacion_st": 2.26, "silabas_s": 4.55, "sh": 0, "y": 0, "esperados": 2, "rioplatenses": 0, "sitios": [{"palabra": "lleve", "sonido": "j", "rioplatense": false, "dudoso": false}, {"palabra": "yerba", "sonido": "j", "rioplatense": false, "dudoso": false}], "fonemas": "boːskerʲeskʌjevʲiɭajerva"}
```

`segundos` is the length without the silence at both ends. `tono_hz` is the median pitch. `variacion_st` is how much the pitch moves, in semitones. `silabas_s` is syllables per second of speech. `sh` and `y` count sounds in the whole audio. `fonemas` is what the recognizer heard, in IPA. An audio with no speech gives `{"archivo": …, "ruta": …, "error": "sin voz"}`. Without `--json` the same values come in one line per audio.

`esperados`, `rioplatenses` and `sitios` are the word-by-word accent check, explained [below](#reading-the-numbers). They appear only when there is a text to compare with: a batch task in `Spanish`, or `--texto`. `esperados` is how many places of the text carry the accent: each “ll” and each “y” that sounds as a consonant. `rioplatenses` is in how many of them the Rioplatense sound was heard. `sitios` has one entry per place, in order: the word (`palabra`), the sound heard there (`sonido`, or `null` if nothing was heard) whether it counts (`rioplatense`) and whether the sound is ambiguous (`dudoso`).

`--minimo 1` makes the command exit with `1` if in any take the share `rioplatenses / esperados` falls below. A take whose text has no “ll” or “y” never fails. With a batch, tasks without audio yet are named on stderr and skipped, and `--texto` is not accepted: each task brings its own text.

### `revisar`

Two forms:

```powershell
python voces.py revisar lote.json --json                              # each take against its own text and language
python voces.py revisar demo "¿Vos querés que lleve la yerba?" --json   # every audio in a folder against one text
```

In the second form, `--idioma` tells the transcriber the language of the audio: a code such as `en` or `zh`, or a name from the table above. The default is `es`. One object per audio:

```json
{"archivo": "yerba", "ruta": "/home/ana/voces/datos/salida/demo/yerba.wav", "coincidencia": 1.0, "guion": "¿Vos querés que lleve la yerba?", "transcripcion": "¿Vos querés que lleve la yerba?", "idioma": "es"}
```

`coincidencia` goes from 0 to 1 and compares word by word, ignoring case, accents and punctuation. Chinese and Japanese are compared character by character. `--minimo 0.9` makes the command exit with `1` if any audio falls below. Tasks without audio yet are named on stderr and skipped.

### `parecido`

Two forms:

```powershell
python voces.py parecido lote.json --json               # each take against the reference of its voice
python voces.py parecido demo --voz arf_09799 --json    # every audio in a folder against one voice
```

In the second form, `--voz` names the voice to compare with: any `hablante` that `listar` shows. One object per audio:

```json
{"archivo": "hola", "ruta": "/home/ana/voces/datos/salida/demo/hola.wav", "voz": "arf_09799", "parecido": 0.83}
```

`parecido` goes from -1 to 1. `--minimo 0.5` makes the command exit with `1` if any take falls below. It needs the voice model and the corpus references, so run `bajar` and `hablantes` first. It reads only the speaker encoder from the model file, so it never loads the whole voice model.

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| `0` | The command did its job and every check passed. | Go on. |
| `1` | It ran, and something needs attention: `validar` found errors, `generar` left a task as `cambiada` or `sin_resultado`, or `medir`, `revisar` or `parecido` found a take under `--minimo`. | Read the output: it names the task. |
| `2` | It could not run: wrong arguments, a file that does not exist, an invalid batch, missing models or a voice without reference. Nothing was generated. | Read the line that starts with `Error:` on stderr. It says how to fix it. |
| `3` | Unexpected failure, with a Python traceback on stderr. The usual cause is running out of memory. | Close other programs or check [Timing and resources](#timing-and-resources). |

If whatever reads the output stops reading before the end, as `| head -3` does, the program stops quietly with `1`. What `generar` had already made stays registered: run it again to go on.

## Files

```
datos/                        VOCES_DATOS. Git ignores it
  hablantes.json              corpus voices: hablante, genero, texto
  propias.json                your own voices: hablante, texto
  modelos/                    VOCES_MODELOS: base-1.7B, fonemas, whisper
  salida/
    ref61/HABLANTE.wav        the reference recording of each voice
    ARCHIVO.wav               the generated takes, in the subfolders the batch names
    registro.jsonl            one line per generated take
```

`registro.jsonl` is how the program knows that an existing audio no longer matches its task. Each line has `archivo`, `hablante`, `texto`, `idioma`, `solo_timbre` and `semilla` as requested, plus `semilla_usada`, `intentos`, `segundos`, `final_db`, `modo`, `computo_s`, `memoria_mb` and `fecha`. It is also the place to look up which seed produced a take. Audios with no line in it are taken as up to date.

| Variable | Default | Use |
|---|---|---|
| `VOCES_DATOS` | `./datos` next to `voces.py` | Where voices, audios and the log live. |
| `VOCES_MODELOS` | `datos/modelos` | Where the models live. Useful to keep 7 GB out of a synced folder. |
| `VOCES_MODO` | chosen from the processor | `directo` or `bloques`. Forces how the voice model runs. |
| `OMP_NUM_THREADS` | all cores | On a laptop, `4` was faster than all cores. |

## Timing and resources

About 6 GB of free memory, 8 GB of disk, no graphics card.

| Step | Time |
|---|---|
| `validar`, `listar` | Under a second. |
| `generar`, loading the model | About half a minute, once per run. |
| `generar`, mode `directo` | About 4 seconds per second of audio, on a Ryzen 5 7600. |
| `generar`, mode `bloques` | 9 to 28 seconds per second of audio, 16 in the middle case, over 90 takes on an i7-1365U laptop. Slower with other programs open. Every take has a fixed cost: eight takes of 1.4 to 3.7 seconds took 39 to 68 seconds each, and 87 the one that needed a second seed. |
| `medir` | About a minute for five audios of seven seconds. Under half a minute for eight takes of a second and a half. |
| `revisar` | About 40 seconds to load the transcriber, then about 15 seconds per audio, short or long: one audio took 54 seconds, five took 108 and eight took 160. |
| `parecido` | About 45 seconds, for one take or for 24: nearly all of it goes into the corpus references. |

`generar` picks the mode by itself. `directo` is for processors that handle the `bfloat16` number format natively. `bloques` is for the rest: it converts each block of the model right before using it, so it does not double the memory.

To estimate a batch: 14 characters are about one second of audio. A 60-character sentence is about 4 seconds of audio, so about 17 seconds of computing in `directo` and a bit over a minute in `bloques`. A task that needs a second seed takes twice as long.

On Windows the program keeps the machine awake while it generates.

To compare machines or modes, read `computo_s` and `memoria_mb` in `datos/salida/registro.jsonl`: `generar` writes them for every take. `memoria_mb` is the peak of the whole run up to that take, so the last line of a run carries the figure that matters. On the i7-1365U laptop, with 16 GB, a run of two takes peaked at 5,720 MB and a run of eight at 5,968 MB, in mode `bloques`.

## Reading the numbers

**`sitios`, the accent word by word.** In Rioplatense Spanish, “ll” and “y” sound like “sh”: “yerba” is “sherba”. The program writes down the sounds the text should have, pairs them in order with the sounds the recognizer heard, and reads which sound landed on each “ll” and each “y”. Read `sonido` like this:

| `sonido` | Meaning |
|---|---|
| `ʃ`, `ɕ`, `s` | The Rioplatense sound. The only ones that count: `rioplatense` is `true`. The recognizer sometimes writes the Argentine “sh” as `s`. |
| `ʒ`, `ʑ` | Doubtful: `dudoso` is `true` and `rioplatense` is `false`. Some Argentines say it this way, but so do Colombians. Listen. |
| `j`, `ʝ`, `ʎ`, `ɟ` | The sound of “hierba”, the one from Spain and from neutral voices. The accent did not come out in that word. |
| Another sound | The recognizer heard something else there. Listen before discarding. |
| `null` | Nothing was heard in that place: the word was swallowed, or the take says something else. Check it with `revisar`. |

If a word fails, try another seed, or a reference with more “ll” and “y” words in it. And if the task has `solo_timbre`, expect it to fail: the accent travels in the way of speaking, not in the timbre. In the comparison, the same sentence in four voices gave 8 of 8 copying the whole reference and 0 of 8 copying only the timbre. In the five published samples, 9 of 11 places count and the other 2 are doubtful.

How far to trust it: on 213 recordings of real people that were not used to choose the criterion, it counted 81% of the places in Argentine speech and none in Colombian or Peruvian speech. So a word that counts is strong evidence, and a word that does not is a reason to listen, not a verdict. With `--minimo 1`, expect good takes to be rejected too. Spain, Mexico and Chile were not tried. Up to version 0.2.0, `ʒ` and `ʑ` counted and `s` did not. The reasons are in [decisiones.md](decisiones.md), in Spanish. Between the WAV and the MP3 of the same take, a sound or two changed.

What the check does not do: it reads Spanish spelling only, so digits and foreign words are not turned into sounds. The pairing steps over them, but a place right next to one is less reliable. A written “sh”, as in “show”, is set apart and never counts as accent.

**`sh` and `y`, the counts.** `sh` counts `ʃ` and `ɕ` in the whole audio and `y` counts `ʝ`, `ʎ` and `ɟ`, without looking at the text. They are what you get when there is no text to compare with. They cannot tell an “sh” that comes from “ll” from one that comes from “shopping”, and they leave out the `s` and the doubtful sounds, so prefer `sitios` whenever you have the text.

**`coincidencia`, the words.** 1 means the transcriber heard the script word for word. Lower values usually mean a missing or changed word. Two harmless causes: the transcriber writes numbers as digits, and it spells brand names its own way.

**`parecido`, the timbre.** Sometimes the model drifts and a sentence sounds like a different person. This number says how close each take is to the reference recording. It tells you what to listen to again. It is not a verdict. In our runs, 23 of 29 takes scored between 0.40 and 0.87 against their own reference. The other 6 scored under 0.30, and three of those were one greeting with three different seeds: the number also moves with the sentence and its intonation, not only with the voice. Takes compared with the reference of another speaker scored between 0.13 and 0.35. So compare seeds of the same sentence with each other, and listen to the one that falls far below the rest. These figures come from 29 short takes of seven voices and were not checked against listening tests.

**`final_db`, the ending.** How loud the last 40 ms are, compared with the voice. Below -24 the take ends in silence, as it should. Near 0 the last word was cut.

The numbers help to discard. Someone listening has the last word.

## Writing text that sounds right

- One sentence per task. Several sentences in one task come out glued together. Generate them apart and join them with a pause.
- Numbers in words: “dos mil quinientos”, not “2500”.
- Brand names and acronyms as they sound.
- The seed changes rhythm and intonation. For a line that matters, generate three or four seeds and choose.
- There is no direct control of emotion. The reference sets the mood.

## When something fails

| Message | Cause | Fix |
|---|---|---|
| `faltan los modelos` | The models are not in `VOCES_MODELOS`. | `python voces.py bajar` |
| `la voz «x» apunta al hablante «y», que no está en los datos` | The speaker is not registered. | `python voces.py hablantes`, or add the voice with `agregar`. `listar` shows the valid names. |
| `usa la voz «x», que no figura en «voces»` | A task names a voice the batch does not define. | Add it to `voces` or fix the name. |
| `ya existe con otro texto, voz o semilla` | The audio was made from an earlier version of the task. | `python voces.py generar lote.json --rehacer` |
| `no cerró la frase, pruebo otra semilla` | The model kept talking past the limit. | Nothing: it retries by itself. |
| `final cortado (-12 dB), pruebo otra semilla` | The last word was cut. | Nothing: it retries by itself. |
| `sin resultado, cambiá el texto o la voz` | Four seeds failed. | Shorten or reword the sentence, or use another voice. |
| `no pude abrir el transcriptor` | The transcriber is not downloaded. | `python voces.py bajar` |
| `para comparar hacen falta los hablantes del corpus` | `parecido` needs the corpus references. | `python voces.py hablantes` |
| Traceback, exit code `3` | Usually out of memory. | Close other programs. Do not run two `generar` at once. |

## Reproducible

- The three models are pinned to a commit in `voces.py`, and the libraries to a version in `requirements.txt`.
- On the same machine and mode, the same task gives the same audio, byte for byte. Between `directo` and `bloques`, or between machines, the takes can differ.
- The numbers of the samples come from `python voces.py medir docs/muestras/clara.mp3 --texto "…"`, with the sentence of each sample, which the [README](../README.md#listen) gives. Those of the comparison come from `python voces.py medir docs/comparacion --texto "¿Vos querés que lleve la yerba?"` and from `revisar` on the same folder. Anyone can run them and compare. The takes themselves come from [`ejemplos/comparacion.json`](../ejemplos/comparacion.json).

## Responsible use

- Clone a voice only with the permission of its owner.
- Audio made with corpus speakers carries the attribution of OpenSLR 61, CC BY-SA 4.0. The line to copy is in the [README](../README.md#credits).
- `datos/` holds recordings and generated audio and is ignored by Git. Keep it that way: do not commit voices.

## Changing the program

```powershell
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest -q
```

The tests run in seconds and need no models, no PyTorch and no network: generation is tested with a stand-in model that returns hand-made takes, and `medir` with a stand-in recognizer. After touching `generar`, also regenerate one known task and compare the file with the old one: it has to be identical.
