"""Voces en español rioplatense, sintetizadas en tu computadora.

  python voces.py bajar                        modelos (una sola vez)
  python voces.py hablantes                    referencias argentinas del corpus SLR61
  python voces.py agregar nombre grabacion.m4a "lo que dice"   tu propia voz
  python voces.py generar ejemplos/lote.json   audios
  python voces.py medir carpeta_o_archivo      acento, tono y ritmo
  python voces.py revisar carpeta "texto"      transcribe y compara con el guion

Los datos van a VOCES_DATOS (por defecto, ./datos). Los modelos, a VOCES_MODELOS (por defecto, dentro de los datos).
"""
import io, json, os, re, sys, time, unicodedata, urllib.request
from pathlib import Path

DATOS = Path(os.environ.get("VOCES_DATOS", Path(__file__).parent / "datos"))
MODELOS, SALIDA, REF = Path(os.environ.get("VOCES_MODELOS", DATOS / "modelos")), DATOS / "salida", DATOS / "salida" / "ref61"
VERSIONES = [  # repo, versión fijada, carpeta
    ("Qwen/Qwen3-TTS-12Hz-1.7B-Base", "fd4b254389122332181a7c3db7f27e918eec64e3", "base-1.7B"),
    ("facebook/wav2vec2-lv-60-espeak-cv-ft", "ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4", "fonemas"),
]
SLR = "https://www.openslr.org/resources/61/"


def bajar():
    from huggingface_hub import snapshot_download
    for repo, rev, carpeta in VERSIONES:
        snapshot_download(repo, revision=rev, local_dir=MODELOS / carpeta, ignore_patterns=["*.h5", "*.msgpack"])
        print("listo", carpeta)


def hablantes():
    """Baja por rangos solo 3 o 4 frases de cada hablante, no el corpus entero (1,8 GB)."""
    import librosa, numpy as np, soundfile as sf
    from collections import defaultdict
    from concurrent.futures import ThreadPoolExecutor
    from remotezip import RemoteZip
    REF.mkdir(parents=True, exist_ok=True)
    marca = re.compile(r"\b(y[aeou]\w*|\w*ll[aeiou]\w*|\w+[aeou]y[aeou]\w*|vos|acá|ten[eé]s|quer[eé]s|pod[eé]s)\b", re.I)
    grupos = defaultdict(list)
    for g in ("female", "male"):
        tsv = urllib.request.urlopen(f"{SLR}line_index_{g}.tsv", timeout=60).read().decode("utf-8")
        texto = {l.split("\t")[0].strip(): l.split("\t")[-1].strip() for l in tsv.splitlines() if l}
        with RemoteZip(f"{SLR}es_ar_{g}.zip") as z:
            for i in z.infolist():
                k = Path(i.filename).stem
                if i.filename.endswith(".wav") and 25 < len(texto.get(k, "")) < 110:
                    grupos[g, "_".join(k.split("_")[:2])].append((i.filename, texto[k]))

    def armar(item):
        (g, quien), frases = item
        frases = sorted(frases, key=lambda f: -len(marca.findall(f[1])))[:4]
        partes, dicho, seg = [], [], 0
        with RemoteZip(f"{SLR}es_ar_{g}.zip") as z:
            for archivo, t in frases:
                if seg > 8: break
                y, sr = sf.read(io.BytesIO(z.read(archivo)))
                y, _ = librosa.effects.trim(y, top_db=35)
                partes += [y / np.abs(y).max() * .7, np.zeros(int(sr * .3))]
                dicho.append(t if t[-1] in "?!." else t + "."); seg += len(y) / sr
        sf.write(REF / f"{quien}.wav", np.concatenate(partes), sr)
        return {"hablante": quien, "genero": "mujer" if g == "female" else "hombre", "texto": " ".join(dicho)}

    with ThreadPoolExecutor(8) as pool:
        lista = sorted(pool.map(armar, grupos.items()), key=lambda r: r["hablante"])
    (DATOS / "hablantes.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(lista), "referencias en", REF)


def agregar(nombre, archivo, texto):
    """Suma una voz propia. Acepta lo que graba un celular (m4a, mp3, ogg, wav). El texto es exactamente lo que se dijo."""
    import subprocess, imageio_ffmpeg, librosa, numpy as np, soundfile as sf
    REF.mkdir(parents=True, exist_ok=True)
    destino = REF / f"{nombre}.wav"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", archivo, "-vn", "-ac", "1", "-ar", "24000", str(destino)], check=True)
    y, hz = sf.read(destino)
    y, _ = librosa.effects.trim(y, top_db=35)
    seg = len(y) / hz
    # Sin silencio al final, el modelo arrastra la última palabra a la frase nueva o corta los finales de golpe.
    sf.write(destino, np.concatenate([y / np.abs(y).max() * .7, np.zeros(hz // 2)]), hz)
    lista = {h["hablante"]: h for h in _propias()}
    lista[nombre] = {"hablante": nombre, "texto": texto}
    (DATOS / "propias.json").write_text(json.dumps(list(lista.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{nombre}: {seg:.1f} s" + ("" if 6 <= seg <= 20 else "  (conviene entre 6 y 20 s)"))


def _propias():
    f = DATOS / "propias.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def _modo():
    """directo: el procesador resuelve bfloat16 solo (Ryzen 7000 y otros). bloques: para el resto. VOCES_MODO lo fuerza."""
    import torch
    modo = os.environ.get("VOCES_MODO")
    if modo not in (None, "", "directo", "bloques"): sys.exit("VOCES_MODO tiene que ser directo o bloques")
    tiene = torch.cpu.get_capabilities()
    return modo or ("directo" if any(tiene.get(k) for k in ("avx512_bf16", "amx_bf16", "bf16")) else "bloques")


def _por_bloques(red):
    """Sin bfloat16 en el procesador cada cuenta se emula y tarda muchísimo. Pasar todo a float32 lo arregla, pero duplica
    la memoria. Acá las capas grandes quedan en bfloat16 y cada bloque de filas pasa a float32 justo antes de usarse."""
    import torch

    class Bloques(torch.nn.Module):
        def __init__(self, capa, filas=256):
            super().__init__()
            self.pesos = [capa.weight.data]  # en una lista, para que float() no los convierta
            self.sesgo = None if capa.bias is None else capa.bias.data.float()
            self.lugar = torch.empty(filas, capa.in_features)

        def forward(self, x):
            partes = [torch.nn.functional.linear(x, self.lugar[:len(p)].copy_(p)) for p in self.pesos[0].split(len(self.lugar))]
            y = torch.cat(partes, -1)
            return y if self.sesgo is None else y + self.sesgo

    def cambiar(modulo):
        for nombre, hijo in list(modulo.named_children()):
            if type(hijo) is torch.nn.Linear: setattr(modulo, nombre, Bloques(hijo))
            else: cambiar(hijo)

    cambiar(red.talker.model.layers)
    tabla = red.talker.model.text_embedding  # la más pesada, y solo se consulta
    for p in [*red.parameters(), *red.buffers()]:
        if p.is_floating_point() and p is not tabla.weight: p.data = p.data.float()
    tabla.register_forward_hook(lambda capa, entrada, salida: salida.float())
    red.speech_tokenizer.model.float()


def _sin_freno():
    """Windows le baja la velocidad a lo que corre de fondo y suspende la notebook al apagar la pantalla. Dura lo que dura el programa."""
    if sys.platform != "win32": return
    import ctypes
    k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetProcessInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    k.SetProcessInformation(k.GetCurrentProcess(), 4, (ctypes.c_ulong * 3)(1, 1, 0), 12)  # sin ahorro de energía
    k.SetThreadExecutionState.argtypes = [ctypes.c_ulong]
    k.SetThreadExecutionState(0x80000003)  # sistema y pantalla despiertos


def _final(y, hz):
    """Cuánto suenan los últimos 40 ms frente a la voz, en dB. Cerca de cero, la última palabra quedó cortada."""
    import numpy as np
    n = int(hz * .04); niveles = [np.sqrt(np.mean(y[i:i + n] ** 2)) for i in range(0, len(y) - n, n)]
    return 20 * np.log10(np.sqrt(np.mean(y[-n:] ** 2)) / np.percentile(niveles, 95) + 1e-6)


def generar(lote):
    """Lote: {"voces": {"nombre": "arf_09799"}, "tareas": [{"voz", "archivo", "texto", "semilla"?, "idioma"?, "solo_timbre"?}]}. Lo hecho no se repite."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    import soundfile as sf, torch
    from qwen_tts import Qwen3TTSModel
    lote = json.loads(Path(lote).read_text(encoding="utf-8"))
    corpus = DATOS / "hablantes.json"
    dichos = {h["hablante"]: h["texto"] for h in (json.loads(corpus.read_text(encoding="utf-8")) if corpus.exists() else []) + _propias()}
    modelo = Qwen3TTSModel.from_pretrained(str(MODELOS / "base-1.7B"), device_map="cpu", dtype=torch.bfloat16, attn_implementation="sdpa")
    modo = _modo(); print("modo", modo, flush=True); _sin_freno()
    if modo == "bloques": _por_bloques(modelo.model)
    voz = {}
    for t in lote["tareas"]:
        destino = SALIDA / f"{t['archivo']}.wav"
        if destino.exists(): continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        quien = lote["voces"][t["voz"]]
        # Con solo_timbre copia el color de la voz y deja la forma de hablar de la referencia.
        clave = quien, bool(t.get("solo_timbre"))
        if clave not in voz:
            voz[clave] = modelo.create_voice_clone_prompt(ref_audio=str(REF / f"{quien}.wav"), ref_text=dichos[quien], x_vector_only_mode=clave[1])
        # A veces el modelo no corta y sigue balbuceando: tope según el largo del texto (unas 14 letras
        # por segundo, 12,5 tokens por segundo) y otra semilla si lo toca. También si corta de golpe la última
        # palabra; ahí se queda con la toma que mejor termina.
        largo = sum(3.5 if c > "\u2e80" else 1 for c in t["texto"])  # un carácter chino dura como tres o cuatro letras
        tope = int((largo / 14 * 1.8 + 2) * 12.5); inicio = time.time(); mejor = None
        for intento in range(4):
            torch.manual_seed(t.get("semilla", 5) + intento)
            audio, hz = modelo.generate_voice_clone(text=t["texto"], language=t.get("idioma", "Spanish"), voice_clone_prompt=voz[clave], max_new_tokens=tope)
            if len(audio[0]) / hz >= (tope - 3) / 12.5:
                print(f"{t['archivo']}: no cerró la frase, pruebo otra semilla", flush=True); continue
            corte = _final(audio[0], hz)
            if mejor is None or corte < mejor[0]: mejor = corte, audio[0]
            if corte < -24: break
            print(f"{t['archivo']}: final cortado ({corte:.0f} dB), pruebo otra semilla", flush=True)
        if mejor is None:
            print(f"{t['archivo']}: sin resultado, cambiá el texto o la voz", flush=True); continue
        sf.write(destino, mejor[1], hz)
        print(f"{t['archivo']}: {len(mejor[1]) / hz:.1f} s de audio en {time.time() - inicio:.0f} s", flush=True)


def _audios(ruta):
    ruta = Path(ruta) if Path(ruta).exists() else SALIDA / ruta
    return sorted(p for p in ruta.rglob("*") if p.suffix in (".wav", ".mp3", ".flac")) if ruta.is_dir() else [ruta]


def medir(*rutas):
    """sh = yeísmo rioplatense («sherba»). y = «hierba». Un audio rioplatense con y/ll tiene que dar sh > 0."""
    import librosa, numpy as np, torch
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
    d = MODELOS / "fonemas"
    simbolo = {v: k for k, v in json.loads((d / "vocab.json").read_text(encoding="utf-8")).items()}
    extractor, red = Wav2Vec2FeatureExtractor.from_pretrained(d), Wav2Vec2ForCTC.from_pretrained(d).eval()
    for f in (a for r in rutas for a in _audios(r)):
        y, _ = librosa.effects.trim(librosa.load(f, sr=16000)[0], top_db=35)
        with torch.no_grad():
            ids = red(**extractor(y, sampling_rate=16000, return_tensors="pt")).logits[0].argmax(-1).tolist()
        fon = [simbolo[a] for a, b in zip(ids, [None] + ids) if a != b and simbolo[a] not in ("<pad>", "<s>", "</s>", "<unk>")]
        s = "".join(fon); tono = librosa.pyin(y, fmin=65, fmax=400, sr=16000)[0]; tono = tono[~np.isnan(tono)]; m = np.median(tono)
        habla = sum(b - a for a, b in librosa.effects.split(y, top_db=32)) / 16000
        print(f"{f.stem:18} {len(y)/16000:5.1f} s  {m:3.0f} Hz  variación {np.std(12*np.log2(tono/m)):.1f}  "
              f"{sum(p[0] in 'aeiouɐəɛɔɪʊ' for p in fon)/habla:.1f} síl/s  sh {len(re.findall('(?<!t)[ʃʒɕʑ]', s))}  y {len(re.findall('[ʝʎɟ]', s))}  {s}", flush=True)


def revisar(ruta, guion):
    import difflib, librosa, torch  # torch carga las bibliotecas de CUDA
    from faster_whisper import WhisperModel
    w = WhisperModel("large-v3-turbo", device="cuda" if torch.cuda.is_available() else "cpu", compute_type="int8", download_root=str(MODELOS / "whisper"))
    limpio = lambda t: re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")).split()
    for f in _audios(ruta):
        t = " ".join(s.text.strip() for s in w.transcribe(librosa.load(f, sr=16000)[0], language="es")[0])
        print(f"{f.stem:18} {difflib.SequenceMatcher(None, limpio(guion), limpio(t)).ratio():.0%}  {t}", flush=True)


if __name__ == "__main__":
    ordenes = dict(bajar=bajar, hablantes=hablantes, agregar=agregar, generar=generar, medir=medir, revisar=revisar)
    if len(sys.argv) < 2 or sys.argv[1] not in ordenes: sys.exit(__doc__)
    ordenes[sys.argv[1]](*sys.argv[2:])
