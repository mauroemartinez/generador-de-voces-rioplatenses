"""Voces en español rioplatense, sintetizadas en tu computadora.

  python voces.py bajar                             modelos, una sola vez
  python voces.py hablantes                         referencias argentinas del corpus OpenSLR 61
  python voces.py agregar NOMBRE GRABACION "TEXTO"  tu propia voz
  python voces.py listar                            voces disponibles
  python voces.py validar LOTE                      revisa el lote sin cargar modelos
  python voces.py generar LOTE                      audios en datos/salida/
  python voces.py medir LOTE                        acento palabra por palabra, tono y ritmo
  python voces.py revisar LOTE                      transcribe y compara con el guion
  python voces.py parecido LOTE                     cuánto se parece cada toma a su voz de referencia

Los datos van a VOCES_DATOS (por defecto, ./datos). Los modelos, a VOCES_MODELOS (por defecto, dentro de los datos).
Con --json cada orden escribe un objeto JSON por línea. Sale con 0 si todo anduvo, 1 si algo no pasó el control,
2 si el pedido estaba mal y 3 si falló por algo inesperado. La referencia completa está en docs/reference.md.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import errno
import io
import itertools
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

__version__ = "0.3.0"

DATOS = Path(os.environ.get("VOCES_DATOS", Path(__file__).parent / "datos"))
MODELOS = Path(os.environ.get("VOCES_MODELOS", DATOS / "modelos"))
SALIDA = DATOS / "salida"
REF = SALIDA / "ref61"  # una grabación de referencia por voz
REGISTRO = SALIDA / "registro.jsonl"  # con qué texto, voz y semilla se hizo cada toma

VERSIONES = [  # repositorio, versión fijada, carpeta
    ("Qwen/Qwen3-TTS-12Hz-1.7B-Base", "fd4b254389122332181a7c3db7f27e918eec64e3", "base-1.7B"),
    ("facebook/wav2vec2-lv-60-espeak-cv-ft", "ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4", "fonemas"),
]
WHISPER = ("large-v3-turbo", "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf")  # modelo y versión fijada
SLR = "https://www.openslr.org/resources/61/"

# Idiomas que acepta el modelo de voz, con el código que usa el transcriptor.
IDIOMAS = {
    "Spanish": "es", "English": "en", "Chinese": "zh", "Portuguese": "pt", "French": "fr",
    "Italian": "it", "German": "de", "Japanese": "ja", "Korean": "ko", "Russian": "ru",
}  # fmt: skip
CLAVES_TAREA = ("voz", "archivo", "texto", "semilla", "idioma", "solo_timbre")
SEMILLA = 5  # la que se usa si la tarea no trae una
FALTAN_MODELOS = "faltan los modelos: corré `python voces.py bajar`"
# Cómo anota el reconocedor la «ll» y la «y» rioplatenses. Sale de probarlo con personas de verdad: ver
# experimentos/calibracion.py. La «s» vale solo en esos sitios, donde el texto no lleva ninguna.
RIOPLATENSES = "ʃɕs"
DUDOSOS = (
    "ʒʑ"  # así anota la variante sonora rioplatense, pero también la «y» fuerte de Colombia: no alcanza para decidir
)
_SH = "ʃʒɕʑ"  # la familia de la «sh», para reconocer la «ch» y emparejar sonidos
# A qué clase pertenece cada símbolo del reconocedor, para emparejar lo que se oyó con lo que dice el texto.
_CLASES = {
    simbolo: clase
    for simbolos, clase in (
        ("aɐɑæʌ", "a"), ("eɛəɜɵœø", "e"), ("iɪɨy", "i"), ("oɔ", "o"), ("uʊɯw", "u"), ("bβvʋ", "b"), ("dðɖ", "d"),
        ("gɡɣ", "g"), ("kqc", "k"), ("xhχħɦ", "x"), ("szθʂʐ", "s"), (_SH, "S"), ("jʝʎɟ", "J"),
        ("lɭɫ", "l"), ("nŋɲɳ", "n"), ("rɾɹɻʁɽ", "r"), ("m", "m"), ("p", "p"), ("f", "f"), ("t", "t"),
    )
    for simbolo in simbolos
}  # fmt: skip
_PARECIDOS = {frozenset(par) for par in ("rd", "sx", "iJ", "lr", "nm", "bu", "gx", "sS", "CS")}  # se suelen confundir

_json = None  # con --json, la salida de verdad: ahí va un objeto por línea y todo lo demás se desvía a stderr


class Fallo(Exception):
    """Un error que se le explica a quien usa el programa, sin traza."""


class SalidaCerrada(Exception):
    """Del otro lado dejaron de leer la salida, como pasa con `| head`."""


def _escribir(texto: str, flujo=None) -> None:
    """Escribe una línea y la entrega en el momento."""
    try:
        print(texto, file=sys.stdout if flujo is None else flujo, flush=True)
    except OSError as e:
        # Un caño cerrado da BrokenPipeError en Linux y en macOS, y «argumento inválido» en Windows.
        if isinstance(e, BrokenPipeError) or (os.name == "nt" and e.errno == errno.EINVAL):
            raise SalidaCerrada from None
        raise


def _apagar(flujo) -> None:
    """Apunta una salida cerrada a la nada, para que el intérprete no falle al vaciarla cuando termina."""
    with contextlib.suppress(OSError, ValueError):  # si no era un archivo de verdad, como en las pruebas, no hace falta
        os.dup2(os.open(os.devnull, os.O_WRONLY), flujo.fileno())


def decir(texto: str) -> None:
    """Un aviso o un avance. Con --json termina en stderr, como todo lo que no sea JSON."""
    _escribir(texto)


def emitir(objeto: dict) -> None:
    """Con --json, un objeto en una línea. Sin --json, nada."""
    if _json is not None:
        _escribir(json.dumps(objeto, ensure_ascii=False), _json)


def mostrar(fila: str, objeto: dict | None = None) -> None:
    """Un resultado: la fila para leer o, con --json, el objeto."""
    if _json is None:
        _escribir(fila)
    elif objeto is not None:
        emitir(objeto)


# ---------------------------------------------------------------------------------------------------------------------
# Modelos y voces de referencia


def bajar() -> int:
    """Baja los tres modelos con versión fija. Después, el programa trabaja sin conexión."""
    from huggingface_hub import snapshot_download

    for repo, version, carpeta in VERSIONES:
        snapshot_download(repo, revision=version, local_dir=MODELOS / carpeta, ignore_patterns=["*.h5", "*.msgpack"])
        decir(f"listo {carpeta}")
    from faster_whisper import download_model

    download_model(WHISPER[0], cache_dir=str(MODELOS / "whisper"), revision=WHISPER[1])
    decir("listo whisper")
    return 0


def hablantes() -> int:
    """Arma una referencia por hablante del corpus. Baja por rangos solo 3 o 4 frases de cada uno, no los 1,8 GB."""
    from collections import defaultdict
    from concurrent.futures import ThreadPoolExecutor

    import librosa
    import numpy as np
    import soundfile as sf
    from remotezip import RemoteZip

    REF.mkdir(parents=True, exist_ok=True)
    # Palabras que muestran el acento: con «y», con «ll» y el voseo.
    marca = re.compile(
        r"\b(y[aeou]\w*|\w*ll[aeiou]\w*|\w+[aeou]y[aeou]\w*|vos|acá|ten[eé]s|quer[eé]s|pod[eé]s)\b", re.I
    )
    grupos = defaultdict(list)
    for genero in ("female", "male"):
        tsv = urllib.request.urlopen(f"{SLR}line_index_{genero}.tsv", timeout=60).read().decode("utf-8")
        texto = {linea.split("\t")[0].strip(): linea.split("\t")[-1].strip() for linea in tsv.splitlines() if linea}
        with RemoteZip(f"{SLR}es_ar_{genero}.zip") as z:
            for i in z.infolist():
                clave = Path(i.filename).stem
                if i.filename.endswith(".wav") and 25 < len(texto.get(clave, "")) < 110:
                    grupos[genero, "_".join(clave.split("_")[:2])].append((i.filename, texto[clave]))

    def armar(item):
        (genero, quien), frases = item
        frases = sorted(frases, key=lambda f: -len(marca.findall(f[1])))[:4]
        partes, dicho, segundos = [], [], 0
        with RemoteZip(f"{SLR}es_ar_{genero}.zip") as z:
            for archivo, frase in frases:
                if segundos > 8:
                    break
                y, hz = sf.read(io.BytesIO(z.read(archivo)))
                y, _ = librosa.effects.trim(y, top_db=35)
                partes += [y / np.abs(y).max() * 0.7, np.zeros(int(hz * 0.3))]
                dicho.append(frase if frase[-1] in "?!." else frase + ".")
                segundos += len(y) / hz
        sf.write(REF / f"{quien}.wav", np.concatenate(partes), hz)
        return {"hablante": quien, "genero": "mujer" if genero == "female" else "hombre", "texto": " ".join(dicho)}

    with ThreadPoolExecutor(8) as pool:
        lista = sorted(pool.map(armar, grupos.items()), key=lambda r: r["hablante"])
    (DATOS / "hablantes.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
    decir(f"{len(lista)} referencias en {REF}")
    return 0


def _propias() -> list[dict]:
    f = DATOS / "propias.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def voces_registradas() -> dict[str, dict]:
    """Las voces que se pueden usar: hablante -> ficha con su texto y su origen (corpus o propia)."""
    corpus = DATOS / "hablantes.json"
    fichas = {}
    for h in json.loads(corpus.read_text(encoding="utf-8")) if corpus.exists() else []:
        fichas[h["hablante"]] = {**h, "origen": "corpus"}
    for h in _propias():
        fichas[h["hablante"]] = {**h, "origen": "propia"}
    return fichas


def agregar(nombre: str, grabacion: str, texto: str) -> int:
    """Suma una voz propia. Acepta lo que graba un celular (m4a, mp3, ogg, wav).
    El texto es exactamente lo que se dijo."""
    if not re.fullmatch(r"[\w-]+", nombre):
        raise Fallo(f"el nombre «{nombre}» tiene que ser una sola palabra, con letras, números o guiones")
    if voces_registradas().get(nombre, {}).get("origen") == "corpus":
        raise Fallo(f"«{nombre}» ya es un hablante del corpus: elegí otro nombre")
    if not Path(grabacion).is_file():
        raise Fallo(f"no encuentro la grabación {grabacion}")
    if not texto.strip():
        raise Fallo("falta el texto: escribí exactamente lo que dice la grabación")
    import subprocess
    import tempfile

    import imageio_ffmpeg
    import librosa
    import numpy as np
    import soundfile as sf

    with tempfile.TemporaryDirectory() as carpeta:
        convertido = Path(carpeta) / "voz.wav"
        ffmpeg = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", grabacion]
        if subprocess.run([*ffmpeg, "-vn", "-ac", "1", "-ar", "24000", str(convertido)]).returncode:
            raise Fallo(f"no pude leer {grabacion}: tiene que ser un audio")
        y, hz = sf.read(convertido)
    y, _ = librosa.effects.trim(y, top_db=35)
    if len(y) < hz or not np.abs(y).max():
        raise Fallo("la grabación está en silencio o dura menos de un segundo")
    segundos = len(y) / hz
    REF.mkdir(parents=True, exist_ok=True)
    # Sin silencio al final, el modelo arrastra la última palabra a la frase nueva o corta los finales de golpe.
    sf.write(REF / f"{nombre}.wav", np.concatenate([y / np.abs(y).max() * 0.7, np.zeros(hz // 2)]), hz)
    lista = {h["hablante"]: h for h in _propias()}
    lista[nombre] = {"hablante": nombre, "texto": texto}
    (DATOS / "propias.json").write_text(
        json.dumps(list(lista.values()), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    decir(f"{nombre}: {segundos:.1f} s" + ("" if 6 <= segundos <= 20 else "  (conviene entre 6 y 20 s)"))
    return 0


def _duracion(wav: Path) -> float | None:
    import wave

    try:
        with wave.open(str(wav)) as w:
            return round(w.getnframes() / w.getframerate(), 1)
    except (wave.Error, OSError, EOFError):
        return None


def listar() -> int:
    """Muestra las voces listas para usar en un lote."""
    fichas = voces_registradas()
    if not fichas:
        decir("Todavía no hay voces. Corré `python voces.py hablantes` o `python voces.py agregar`.")
    for hablante, ficha in fichas.items():
        segundos = _duracion(REF / f"{hablante}.wav")
        duracion = "sin grabación" if segundos is None else f"{segundos:4.1f} s"
        mostrar(
            f"{hablante:14} {ficha['origen']:7} {ficha.get('genero', ''):7} {duracion}  {ficha['texto']}",
            {"hablante": hablante, "origen": ficha["origen"], "genero": ficha.get("genero"), "segundos": segundos,
             "texto": ficha["texto"]},
        )  # fmt: skip
    return 0


# ---------------------------------------------------------------------------------------------------------------------
# El lote


def validar_lote(lote, voces: dict | None = None) -> tuple[list[str], list[str]]:
    """Revisa un lote y devuelve (errores, avisos). Con las voces registradas controla además que cada una exista."""
    errores, avisos = [], []
    if not isinstance(lote, dict):
        return ["el lote tiene que ser un objeto con «voces» y «tareas»"], avisos
    for clave in [k for k in lote if k not in ("$schema", "voces", "tareas")]:
        avisos.append(f"no conozco la clave «{clave}» del lote: se ignora")
    alias = lote.get("voces")
    tareas = lote.get("tareas")
    if not isinstance(alias, dict) or not alias or not all(isinstance(v, str) and v for v in alias.values()):
        errores.append(
            '«voces» tiene que ser un objeto que una cada nombre con un hablante, como {"narradora": "arf_09799"}'
        )
        alias = {}
    if not isinstance(tareas, list) or not tareas:
        errores.append("«tareas» tiene que ser una lista con al menos una frase")
        tareas = []

    for nombre, hablante in alias.items():
        if voces is None:
            continue
        if hablante not in voces:
            errores.append(f"la voz «{nombre}» apunta al hablante «{hablante}», que no está en los datos: "
                           "corré `python voces.py hablantes` o sumá la voz con `agregar`")  # fmt: skip
        elif not (REF / f"{hablante}.wav").exists():
            errores.append(f"falta la grabación de referencia de «{hablante}»: {REF / (hablante + '.wav')}")

    vistos, usadas = {}, set()
    for n, t in enumerate(tareas, 1):
        if not isinstance(t, dict):
            errores.append(f"tarea {n}: tiene que ser un objeto con «voz», «archivo» y «texto»")
            continue
        archivo = t.get("archivo")
        donde = f"tarea {n} ({archivo})" if isinstance(archivo, str) and archivo else f"tarea {n}"
        for clave in [k for k in t if k not in CLAVES_TAREA]:
            parecida = difflib.get_close_matches(clave, CLAVES_TAREA, 1)
            pista = f". ¿Quisiste «{parecida[0]}»?" if parecida else ""
            avisos.append(f"{donde}: no conozco la clave «{clave}», se ignora{pista}")

        voz = t.get("voz")
        if not isinstance(voz, str) or not voz:
            errores.append(f"{donde}: falta «voz»")
        elif alias and voz not in alias:
            errores.append(f"{donde}: usa la voz «{voz}», que no figura en «voces». Hay: {', '.join(alias)}")
        else:
            usadas.add(voz)

        if not isinstance(archivo, str) or not archivo:
            errores.append(f"{donde}: falta «archivo», el nombre del audio sin extensión")
        elif problema := _archivo_invalido(archivo):
            errores.append(f"{donde}: «archivo» {problema}")
        elif archivo.lower() in vistos:
            errores.append(f"{donde}: repite el archivo de la tarea {vistos[archivo.lower()]}, se generaría una sola")
        else:
            vistos[archivo.lower()] = n

        texto = t.get("texto")
        if not isinstance(texto, str) or not texto.strip():
            errores.append(f"{donde}: falta «texto»")
        else:
            if re.search(r"\d", texto):
                avisos.append(f"{donde}: el texto tiene números. Suelen sonar mejor escritos con letras")
            if len(re.findall(r"[.!?…]+[\"»”)]*\s+\S", texto)) >= 2:
                avisos.append(f"{donde}: son varias oraciones. Suelen salir pegadas: conviene una por archivo")

        semilla = t.get("semilla", SEMILLA)
        if isinstance(semilla, bool) or not isinstance(semilla, int) or not 0 <= semilla < 2**31:
            errores.append(f"{donde}: «semilla» tiene que ser un número entero, cero o mayor")
        idioma = t.get("idioma", "Spanish")
        if not isinstance(idioma, str) or idioma not in IDIOMAS:
            errores.append(f"{donde}: no conozco el idioma «{idioma}». Opciones: {', '.join(IDIOMAS)}")
        if not isinstance(t.get("solo_timbre", False), bool):
            errores.append(f"{donde}: «solo_timbre» tiene que ser true o false")

    for nombre in [a for a in alias if a not in usadas]:
        avisos.append(f"la voz «{nombre}» no se usa en ninguna tarea")
    return errores, avisos


def _archivo_invalido(archivo: str) -> str | None:
    """Los audios quedan siempre dentro de la carpeta de salida, con barras comunes para separar subcarpetas."""
    partes = archivo.split("/")
    if re.search(r'[\\:*?"<>|\x00-\x1f]', archivo):
        return 'no puede tener \\ : * ? " < > |. Para subcarpetas usá /'
    if any(p in ("", ".", "..") or p != p.strip() for p in partes):
        return "tiene que ser una ruta simple dentro de la carpeta de salida, como demo/hola"
    if re.search(r"\.(wav|mp3|flac)$", archivo, re.I):
        return "va sin extensión: el programa le agrega .wav"
    return None


def leer_json(ruta) -> object:
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except OSError:
        raise Fallo(f"no encuentro el archivo {ruta}") from None
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise Fallo(f"{ruta} no es un JSON válido: {e}") from None


def leer_lote(ruta, avisar: bool = False) -> dict:
    """El lote, ya revisado. Si tiene errores corta acá, antes de cargar ningún modelo."""
    lote = leer_json(ruta)
    errores, avisos = validar_lote(lote, voces_registradas())
    for aviso in avisos if avisar else []:
        decir(f"Aviso: {aviso}")
    if errores:
        raise Fallo(f"el lote {ruta} tiene {len(errores)} error(es):\n  " + "\n  ".join(errores))
    return lote


def segundos_estimados(texto: str) -> float:
    """Cuánto dura un texto dicho en voz alta: unas 14 letras por segundo. Un carácter chino dura como tres o cuatro."""
    return sum(3.5 if c > "\u2e80" else 1 for c in texto) / 14


def tope_tokens(texto: str) -> int:
    """Lo máximo que puede durar una frase, en tokens del modelo (12,5 por segundo): casi el doble de lo estimado,
    más dos segundos. Si el modelo llega al tope es que no cerró la frase."""
    return int((segundos_estimados(texto) * 1.8 + 2) * 12.5)


def receta(tarea: dict, hablante: str) -> dict:
    """Lo que define una toma. Si cambia algo de esto, el audio que ya existe quedó viejo."""
    return {
        "hablante": hablante,
        "texto": tarea["texto"],
        "idioma": tarea.get("idioma", "Spanish"),
        "solo_timbre": bool(tarea.get("solo_timbre")),
        "semilla": tarea.get("semilla", SEMILLA),
    }


def estado(tarea: dict, hablante: str, existe: bool, anterior: dict | None) -> str:
    """pendiente: falta el audio. hecha: ya está. cambiada: está, pero se hizo con otro texto, voz o semilla.
    Los audios que no figuran en el registro se dan por buenos."""
    if not existe:
        return "pendiente"
    if anterior is None or all(anterior.get(k) == v for k, v in receta(tarea, hablante).items()):
        return "hecha"
    return "cambiada"


def _ultimas_tomas() -> dict[str, dict]:
    tomas = {}
    if REGISTRO.exists():
        for linea in REGISTRO.read_text(encoding="utf-8").splitlines():
            try:
                toma = json.loads(linea)
                tomas[toma["archivo"]] = toma
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
    return tomas


def _plan(lote: dict) -> list[tuple[dict, str, Path, str]]:
    """Para cada tarea: su hablante, dónde va el audio y en qué estado está."""
    tomas = _ultimas_tomas()
    plan = []
    for t in lote["tareas"]:
        hablante, destino = lote["voces"][t["voz"]], SALIDA / f"{t['archivo']}.wav"
        plan.append((t, hablante, destino, estado(t, hablante, destino.exists(), tomas.get(t["archivo"]))))
    return plan


def validar(ruta: str) -> int:
    """Revisa un lote sin cargar modelos y dice cuánto falta generar."""
    resumen = {"lote": str(ruta), "valido": False, "tareas": 0, "errores": [], "avisos": []}
    try:
        lote = leer_json(ruta)
    except Fallo as e:
        if not Path(ruta).is_file():
            raise
        resumen["errores"] = [str(e)]
        lote = None
    if lote is not None:
        resumen["errores"], resumen["avisos"] = validar_lote(lote, voces_registradas())
        tareas = lote.get("tareas") if isinstance(lote, dict) else None
        resumen["tareas"] = len(tareas) if isinstance(tareas, list) else 0
    if lote is not None and not resumen["errores"]:
        plan = _plan(lote)
        cuenta = {e: sum(1 for p in plan if p[3] == e) for e in ("pendiente", "hecha", "cambiada")}
        segundos = round(sum(segundos_estimados(t["texto"]) for t, _, _, e in plan if e == "pendiente"), 1)
        resumen |= {"valido": True, "pendientes": cuenta["pendiente"], "hechas": cuenta["hecha"],
                    "cambiadas": cuenta["cambiada"], "audio_estimado_s": segundos}  # fmt: skip
        mostrar(f"{ruta}: {len(plan)} tareas. Faltan {cuenta['pendiente']}, ya están {cuenta['hecha']}.")
        if cuenta["cambiada"]:
            mostrar(
                f"{cuenta['cambiada']} ya existen con otro texto, voz o semilla: `generar --rehacer` las actualiza."
            )
        if segundos:
            mostrar(f"Falta generar unos {segundos:.0f} s de audio. Calculá entre 4 y 30 s de espera por cada segundo, "
                    "según el procesador, más la carga del modelo.")  # fmt: skip
    for aviso in resumen["avisos"]:
        mostrar(f"Aviso: {aviso}")
    for error in resumen["errores"]:
        mostrar(f"Error: {error}")
    cierre = (
        "Sin errores." if resumen["valido"] else f"{len(resumen['errores'])} error(es): corregilos antes de generar."
    )
    mostrar(cierre, resumen)
    return 0 if resumen["valido"] else 1


# ---------------------------------------------------------------------------------------------------------------------
# Generar


def elegir_modo(forzado: str | None, procesador: dict) -> str:
    """directo: el procesador resuelve bfloat16 solo (Ryzen 7000 y otros). bloques: para el resto.
    VOCES_MODO lo fuerza."""
    if forzado not in (None, "", "directo", "bloques"):
        raise Fallo("VOCES_MODO tiene que ser directo o bloques")
    return forzado or ("directo" if any(procesador.get(k) for k in ("avx512_bf16", "amx_bf16", "bf16")) else "bloques")


def _por_bloques(red) -> None:
    """Sin bfloat16 en el procesador cada cuenta se emula y tarda muchísimo. Pasar todo a float32 lo arregla, pero
    duplica la memoria. Acá las capas grandes quedan en bfloat16 y cada bloque de filas pasa a float32 justo antes
    de usarse."""
    import torch

    class Bloques(torch.nn.Module):
        def __init__(self, capa, filas=256):
            super().__init__()
            self.pesos = [capa.weight.data]  # en una lista, para que float() no los convierta
            self.sesgo = None if capa.bias is None else capa.bias.data.float()
            self.lugar = torch.empty(filas, capa.in_features)

        def forward(self, x):
            partes = [
                torch.nn.functional.linear(x, self.lugar[: len(p)].copy_(p))
                for p in self.pesos[0].split(len(self.lugar))
            ]
            y = torch.cat(partes, -1)
            return y if self.sesgo is None else y + self.sesgo

    def cambiar(modulo):
        for nombre, hijo in list(modulo.named_children()):
            if type(hijo) is torch.nn.Linear:
                setattr(modulo, nombre, Bloques(hijo))
            else:
                cambiar(hijo)

    cambiar(red.talker.model.layers)
    tabla = red.talker.model.text_embedding  # la más pesada, y solo se consulta
    for p in [*red.parameters(), *red.buffers()]:
        if p.is_floating_point() and p is not tabla.weight:
            p.data = p.data.float()
    tabla.register_forward_hook(lambda capa, entrada, salida: salida.float())
    red.speech_tokenizer.model.float()


def _sin_freno() -> None:
    """Windows le baja la velocidad a lo que corre de fondo y suspende la notebook al apagar la pantalla.
    Dura lo que dura el programa."""
    if sys.platform != "win32":
        return
    import ctypes

    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetProcessInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    k.SetProcessInformation(k.GetCurrentProcess(), 4, (ctypes.c_ulong * 3)(1, 1, 0), 12)  # sin ahorro de energía
    k.SetThreadExecutionState.argtypes = [ctypes.c_ulong]
    k.SetThreadExecutionState(0x80000003)  # sistema y pantalla despiertos


def memoria_maxima_mb() -> int | None:
    """Lo máximo que el programa llegó a ocupar en la memoria del equipo hasta ahora, en MB."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class Contadores(ctypes.Structure):  # PROCESS_MEMORY_COUNTERS
                _fields_ = [("cb", wintypes.DWORD), ("fallos", wintypes.DWORD), ("maximo", ctypes.c_size_t)] + [
                    (f"otro{n}", ctypes.c_size_t) for n in range(7)
                ]

            cuenta = Contadores()
            cuenta.cb = ctypes.sizeof(Contadores)
            nucleo, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
            nucleo.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            if not psapi.GetProcessMemoryInfo(nucleo.GetCurrentProcess(), ctypes.byref(cuenta), cuenta.cb):
                return None
            return round(cuenta.maximo / 2**20)
        import resource

        maximo = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # en Linux viene en kB; en macOS, en bytes
        return round(maximo / (2**20 if sys.platform == "darwin" else 2**10))
    except (OSError, ValueError, ImportError, AttributeError):
        return None


def final_db(y, hz: int) -> float:
    """Cuánto suenan los últimos 40 ms frente a la voz, en dB. Cerca de cero, la última palabra quedó cortada."""
    import numpy as np

    n = int(hz * 0.04)
    niveles = [np.sqrt(np.mean(y[i : i + n] ** 2)) for i in range(0, len(y) - n, n)]
    return float(20 * np.log10(np.sqrt(np.mean(y[-n:] ** 2)) / np.percentile(niveles, 95) + 1e-6))


def _cargar_modelo():
    if not (MODELOS / "base-1.7B" / "model.safetensors").exists():
        raise Fallo(FALTAN_MODELOS)
    import torch
    from qwen_tts import Qwen3TTSModel

    carpeta = str(MODELOS / "base-1.7B")
    modelo = Qwen3TTSModel.from_pretrained(carpeta, device_map="cpu", dtype=torch.bfloat16, attn_implementation="sdpa")
    modo = elegir_modo(os.environ.get("VOCES_MODO"), torch.cpu.get_capabilities())
    decir(f"modo {modo}")
    _sin_freno()
    if modo == "bloques":
        _por_bloques(modelo.model)
    return modelo, modo


def generar(ruta: str, rehacer: bool = False) -> int:
    """Genera los audios del lote que falten. Lo hecho no se repite: si cambió el texto, la voz o la semilla de una
    toma que ya existe, avisa y la deja como está, salvo que se pida rehacer."""
    os.environ["HF_HUB_OFFLINE"] = "1"  # antes de importar nada: los modelos ya están en el disco
    lote = leer_lote(ruta, avisar=True)
    voces = voces_registradas()
    modelo, voz, cuenta = None, {}, {"generada": 0, "ya_estaba": 0, "cambiada": 0, "sin_resultado": 0}
    for t, hablante, destino, situacion in _plan(lote):
        ficha = {"archivo": t["archivo"], "ruta": destino.resolve().as_posix()}
        if situacion == "hecha" or (situacion == "cambiada" and not rehacer):
            if situacion == "cambiada":
                decir(f"{t['archivo']}: ya existe con otro texto, voz o semilla. Queda como está: usá --rehacer")
            situacion = "ya_estaba" if situacion == "hecha" else situacion
            cuenta[situacion] += 1
            emitir({**ficha, "estado": situacion})
            continue
        if modelo is None:
            import soundfile as sf
            import torch

            modelo, modo = _cargar_modelo()
        destino.parent.mkdir(parents=True, exist_ok=True)
        # Con solo_timbre copia el color de la voz y deja la forma de hablar de la referencia.
        clave = hablante, bool(t.get("solo_timbre"))
        if clave not in voz:
            voz[clave] = modelo.create_voice_clone_prompt(
                ref_audio=str(REF / f"{hablante}.wav"), ref_text=voces[hablante]["texto"], x_vector_only_mode=clave[1]
            )
        # A veces el modelo no corta y sigue balbuceando: tope según el largo del texto y otra semilla si lo toca.
        # También si corta de golpe la última palabra; ahí se queda con la toma que mejor termina.
        tope, inicio, mejor = tope_tokens(t["texto"]), time.time(), None
        for intento in range(4):
            semilla = t.get("semilla", SEMILLA) + intento
            torch.manual_seed(semilla)
            audio, hz = modelo.generate_voice_clone(
                text=t["texto"], language=t.get("idioma", "Spanish"), voice_clone_prompt=voz[clave], max_new_tokens=tope
            )
            if len(audio[0]) / hz >= (tope - 3) / 12.5:
                decir(f"{t['archivo']}: no cerró la frase, pruebo otra semilla")
                continue
            corte = final_db(audio[0], hz)
            if mejor is None or corte < mejor[0]:
                mejor = corte, audio[0], semilla
            if corte < -24:
                break
            decir(f"{t['archivo']}: final cortado ({corte:.0f} dB), pruebo otra semilla")
        if mejor is None:
            decir(f"{t['archivo']}: sin resultado, cambiá el texto o la voz")
            cuenta["sin_resultado"] += 1
            emitir({**ficha, "estado": "sin_resultado"})
            continue
        sf.write(destino, mejor[1], hz)
        toma = {
            "archivo": t["archivo"], **receta(t, hablante), "semilla_usada": mejor[2], "intentos": intento + 1,
            "segundos": round(len(mejor[1]) / hz, 2), "final_db": round(mejor[0], 1), "modo": modo,
            "computo_s": round(time.time() - inicio), "memoria_mb": memoria_maxima_mb(),
            "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }  # fmt: skip
        with REGISTRO.open("a", encoding="utf-8") as registro:
            registro.write(json.dumps(toma, ensure_ascii=False) + "\n")
        decir(f"{t['archivo']}: {len(mejor[1]) / hz:.1f} s de audio en {time.time() - inicio:.0f} s")
        cuenta["generada"] += 1
        emitir(
            {**ficha, "estado": "generada"}
            | {k: toma[k] for k in ("segundos", "semilla_usada", "intentos", "final_db", "computo_s", "memoria_mb")}
        )
    resumen = [f"{cuenta['generada']} generadas", f"{cuenta['ya_estaba']} ya estaban"]
    if cuenta["cambiada"]:
        resumen.append(f"{cuenta['cambiada']} con cambios sin rehacer")
    if cuenta["sin_resultado"]:
        resumen.append(f"{cuenta['sin_resultado']} sin resultado")
    decir("Listo: " + ", ".join(resumen) + ".")
    return 1 if cuenta["cambiada"] or cuenta["sin_resultado"] else 0


# ---------------------------------------------------------------------------------------------------------------------
# Controles: acento, guion y parecido de la voz


def _audios(ruta) -> list[Path]:
    """Los audios de una carpeta o un archivo. La ruta puede ser relativa a la carpeta de salida."""
    lugar = Path(ruta) if Path(ruta).exists() else SALIDA / ruta
    if not lugar.exists():
        raise Fallo(f"no encuentro {ruta} ni {SALIDA / ruta}")
    if not lugar.is_dir():
        return [lugar]
    audios = sorted(p for p in lugar.rglob("*") if p.suffix.lower() in (".wav", ".mp3", ".flac"))
    if not audios:
        raise Fallo(f"no hay audios en {lugar}")
    return audios


def colapsar(ids: list[int], simbolo: dict[int, str]) -> list[str]:
    """De la salida cuadro por cuadro del reconocedor a la lista de sonidos: sin repetidos seguidos ni marcas."""
    marcas = ("<pad>", "<s>", "</s>", "<unk>")
    return [simbolo[i] for i, _ in itertools.groupby(ids) if simbolo[i] not in marcas]


def contar_acento(fonemas: str) -> tuple[int, int]:
    """(sh, y). sh cuenta el sonido rioplatense de «ll» e «y» («sherba»); y, el de «hierba».
    La «ch» no cuenta: es una t seguida de sh. Las dudosas tampoco. Ni la «s», que sin el texto puede ser cualquiera."""
    return len(re.findall("(?<!t)[ʃɕ]", fonemas)), len(re.findall("[ʝʎɟ]", fonemas))


def sonidos_del_texto(texto: str) -> list[tuple[str, str | None]]:
    """Los sonidos que tendría que tener el texto, de a uno, como (clase, palabra). La palabra va solo en los sitios
    donde se nota el acento, que llevan la clase «Y»: cada «ll» y cada «y» que suena como consonante. La «y»
    suelta y la del final de «hoy» o «muy» son vocales. Un «sh» escrito, como en «show», va aparte con la clase
    «S», porque suena igual en cualquier acento. Alcanza para ubicar cada palabra en el audio, no para más."""
    sonidos: list[tuple[str, str | None]] = []
    for palabra in re.findall(r"[^\W\d_]+", texto.lower()):
        p, i = palabra.translate(str.maketrans("áéíóúàèìòù", "aeiouaeiou")), 0
        while i < len(p):
            c, sigue, paso = p[i], p[i + 1 : i + 2], 2
            if c + sigue == "ll":
                sonidos.append(("Y", palabra))
            elif c + sigue == "ch":
                sonidos.append(("C", None))
            elif c + sigue == "sh" and not (i == 2 and p.startswith("desh")):  # en «deshacer» la hache es muda
                sonidos.append(("S", None))
            elif c + sigue == "rr":
                sonidos.append(("r", None))
            elif c + sigue in ("qu", "gu") and p[i + 2 : i + 3] in ("e", "i"):
                sonidos.append(("k" if c == "q" else "g", None))
            else:
                paso = 1
                if c == "y":
                    sonidos.append(("Y", palabra) if sigue and sigue in "aeiou" else ("i", None))
                elif c in "cg" and sigue and sigue in "ei":
                    sonidos.append(("s" if c == "c" else "x", None))
                elif c == "x":
                    sonidos += [("k", None), ("s", None)]
                elif c != "h":
                    clase = {"c": "k", "q": "k", "j": "x", "ñ": "n", "v": "b", "w": "u", "z": "s", "ü": "u"}.get(c, c)
                    if clase in "abdefgiklmnoprstux":
                        sonidos.append((clase, None))
            i += paso
    return sonidos


def sonidos_oidos(fonemas: str) -> list[tuple[str, str]]:
    """Lo que oyó el reconocedor, de a un sonido, como (clase, símbolo). La «ch» va aparte, con la clase «C»:
    es una t seguida de sh. Las marcas de largo y de matiz no cuentan."""
    oidos, i = [], 0
    while i < len(fonemas):
        if fonemas[i] == "t" and fonemas[i + 1 : i + 2] and fonemas[i + 1] in _SH:
            oidos.append(("C", fonemas[i : i + 2]))
            i += 1
        elif fonemas[i] in _CLASES:
            oidos.append((_CLASES[fonemas[i]], fonemas[i]))
        i += 1
    return oidos


def _distancia(esperado: str, oido: str) -> float:
    """Cuánto cuesta dar por bueno que un sonido esperado se oyó como otro: nada si es el mismo, la mitad si se
    suelen confundir y uno si no tienen nada que ver."""
    if esperado == oido:
        return 0.0
    if esperado == "Y":  # el sitio del acento: vale tanto el sonido rioplatense como el de «hierba»
        return {"S": 0.0, "J": 0.0, "s": 0.5, "i": 0.5}.get(oido, 1.0)
    if (esperado in "aeiou" and oido in "aeiou") or frozenset((esperado, oido)) in _PARECIDOS:
        return 0.5
    return 1.0


def acento_por_palabra(texto: str, fonemas: str) -> list[dict]:
    """Dice qué se oyó en cada «ll» y cada «y» del texto, y si fue el sonido rioplatense. Escribe los sonidos que
    tendría que tener el texto, los empareja en orden con los que oyó el reconocedor y mira cuál quedó frente a
    cada sitio. Un «sh» que cae en otro lado, como el de «show», no suma. Devuelve una ficha por sitio, en orden:
    {"palabra", "sonido", "rioplatense", "dudoso"}. El sonido es None si en ese lugar no se oyó nada. Dudoso es que
    se oyó un sonido que también tienen otros acentos: no cuenta como rioplatense ni prueba que falló."""
    esperados, oidos, hueco = sonidos_del_texto(texto), sonidos_oidos(fonemas), 0.7
    n, m = len(esperados), len(oidos)
    costo = [[j * hueco for j in range(m + 1)]] + [[(i + 1) * hueco] + [0.0] * m for i in range(n)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            juntos = costo[i - 1][j - 1] + _distancia(esperados[i - 1][0], oidos[j - 1][0])
            costo[i][j] = min(juntos, costo[i - 1][j] + hueco, costo[i][j - 1] + hueco)
    sitios, i, j = [], n, m
    while i:  # desanda el camino más barato, del final al principio
        if j and abs(costo[i][j] - costo[i - 1][j - 1] - _distancia(esperados[i - 1][0], oidos[j - 1][0])) < 1e-9:
            i, j = i - 1, j - 1
            oido = oidos[j][1]
        elif j and abs(costo[i][j] - costo[i][j - 1] - hueco) < 1e-9:
            j -= 1  # un sonido de más en el audio
            continue
        else:
            i, oido = i - 1, None  # un sonido del texto que no se oyó
        if esperados[i][0] == "Y":
            sitios.append(
                {
                    "palabra": esperados[i][1],
                    "sonido": oido,
                    "rioplatense": bool(oido) and oido in RIOPLATENSES,
                    "dudoso": bool(oido) and oido in DUDOSOS,
                }
            )
    return sitios[::-1]


def medir(rutas: list[str], texto: str | None = None, minimo: float = 0.0) -> int:
    """Escucha cada audio con un reconocedor de sonidos y muestra acento, tono y ritmo.
    Con un lote, o con el texto de lo que dice el audio, además controla el acento palabra por palabra: cuántas
    de las «ll» y las «y» del texto sonaron rioplatenses, y qué se oyó en las que no."""
    del_lote = _pares_del_lote(rutas, texto, "--texto")
    if del_lote is not None:  # el acento se controla en las frases en español
        archivos = [(f, t["texto"] if t.get("idioma", "Spanish") == "Spanish" else None) for f, t, _ in del_lote]
    else:
        archivos = [(a, texto) for r in rutas for a in _audios(r)]
    carpeta = MODELOS / "fonemas"
    if not (carpeta / "vocab.json").exists():
        raise Fallo(FALTAN_MODELOS)
    import librosa
    import numpy as np
    import torch
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC

    simbolo = {v: k for k, v in json.loads((carpeta / "vocab.json").read_text(encoding="utf-8")).items()}
    extractor, red = Wav2Vec2FeatureExtractor.from_pretrained(carpeta), Wav2Vec2ForCTC.from_pretrained(carpeta).eval()
    flojas = 0
    for f, guion in archivos:
        ficha = {"archivo": f.stem, "ruta": f.resolve().as_posix()}
        y, _ = librosa.effects.trim(librosa.load(f, sr=16000)[0], top_db=35)
        habla = sum(b - a for a, b in librosa.effects.split(y, top_db=32)) / 16000 if len(y) else 0
        if habla < 0.1:
            mostrar(f"{f.stem:18} sin voz", {**ficha, "error": "sin voz"})
            continue
        with torch.no_grad():
            ids = red(**extractor(y, sampling_rate=16000, return_tensors="pt")).logits[0].argmax(-1).tolist()
        fonemas = colapsar(ids, simbolo)
        dicho = "".join(fonemas)
        sh, ye = contar_acento(dicho)
        control, nota = {}, ""
        if guion is not None:
            sitios = acento_por_palabra(guion, dicho)
            bien = sum(s["rioplatense"] for s in sitios)
            flojas += bool(sitios) and bien / len(sitios) < minimo
            control = {"esperados": len(sitios), "rioplatenses": bien, "sitios": sitios}
            nota = f"  acento {bien} de {len(sitios)}" + _sitios_fallados(sitios)
        tono = librosa.pyin(y, fmin=65, fmax=400, sr=16000)[0]
        tono = tono[~np.isnan(tono)]
        mediana = np.median(tono) if len(tono) else float("nan")
        variacion = np.std(12 * np.log2(tono / mediana)) if len(tono) else float("nan")
        silabas = sum(p[0] in "aeiouɐəɛɔɪʊ" for p in fonemas) / habla
        mostrar(
            f"{f.stem:18} {len(y) / 16000:5.1f} s  {mediana:3.0f} Hz  variación {variacion:.1f}  "
            f"{silabas:.1f} síl/s  sh {sh}  y {ye}{nota}  {dicho}",
            {**ficha, "segundos": round(len(y) / 16000, 2), "tono_hz": _redondo(mediana, 1),
             "variacion_st": _redondo(variacion, 2), "silabas_s": round(silabas, 2), "sh": sh, "y": ye,
             **control, "fonemas": dicho},
        )  # fmt: skip
    return 1 if flojas else 0


def _sitios_fallados(sitios: list[dict]) -> str:
    """Para leer de un vistazo en qué palabras no sonó el acento y qué se oyó ahí."""
    fallados = [
        f"{s['palabra']} «{s['sonido']}»{' dudosa' if s['dudoso'] else ''}"
        if s["sonido"]
        else f"{s['palabra']} sin sonido"
        for s in sitios
        if not s["rioplatense"]
    ]
    return f" ({', '.join(fallados)})" if fallados else ""


def _redondo(valor, decimales: int) -> float | None:
    return None if valor != valor else round(float(valor), decimales)


def palabras(texto: str) -> list[str]:
    """El texto en minúsculas, sin acentos ni signos, partido en palabras.
    Los caracteres chinos y japoneses van de a uno, porque se escriben sin espacios."""
    sin_marcas = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return "".join(" " if not c.isalnum() else f" {c} " if c > "\u2e80" else c for c in sin_marcas).split()


def coincidencia(guion: str, dicho: str) -> float:
    """De 0 a 1, cuánto de lo transcripto coincide con el guion, palabra por palabra."""
    return difflib.SequenceMatcher(None, palabras(guion), palabras(dicho)).ratio()


def _pares_del_lote(rutas: list[str], extra: str | None, sobra: str) -> list[tuple[Path, dict, str]] | None:
    """Si lo que se pasó es un lote, devuelve (audio, tarea, hablante) de cada toma ya generada."""
    if not any(str(r).lower().endswith(".json") for r in rutas):
        return None
    if len(rutas) > 1 or extra is not None:
        raise Fallo(f"con un lote va un solo archivo y sin {sobra}: cada tarea ya lo trae")
    ruta, pares = rutas[0], []
    for t, hablante, destino, _ in _plan(leer_lote(ruta)):
        if destino.exists():
            pares.append((destino, t, hablante))
        else:
            decir(f"{t['archivo']}: todavía no se generó")
    if not pares:
        raise Fallo(f"ninguna tarea de {ruta} tiene su audio: corré `python voces.py generar {ruta}`")
    return pares


def revisar(ruta: str, guion: str | None = None, idioma: str = "es", minimo: float = 0.0) -> int:
    """Transcribe cada audio y lo compara con lo que tenía que decir. Con un lote, usa el texto y el idioma de cada
    tarea. Con una carpeta o un audio, hay que pasar el guion."""
    del_lote = _pares_del_lote([ruta], guion, "guion")
    if del_lote is not None:
        pares = [(f, t["texto"], IDIOMAS[t.get("idioma", "Spanish")]) for f, t, _ in del_lote]
    elif guion is None:
        raise Fallo('falta el guion: `python voces.py revisar carpeta "lo que tenía que decir"`, o pasá un lote')
    else:
        pares = [(f, guion, IDIOMAS.get(idioma, idioma)) for f in _audios(ruta)]
    import librosa
    import torch  # isort: skip. Va antes que el transcriptor: carga las bibliotecas de CUDA
    from faster_whisper import WhisperModel  # isort: skip

    try:
        transcriptor = WhisperModel(
            WHISPER[0], device="cuda" if torch.cuda.is_available() else "cpu", compute_type="int8",
            download_root=str(MODELOS / "whisper"), revision=WHISPER[1], local_files_only=True,
        )  # fmt: skip
    except Exception as e:
        raise Fallo(
            f"no pude abrir el transcriptor ({type(e).__name__}). Si falta, corré `python voces.py bajar`"
        ) from e
    flojas = 0
    for f, texto, codigo in pares:
        trozos = transcriptor.transcribe(librosa.load(f, sr=16000)[0], language=codigo)[0]
        dicho = " ".join(s.text.strip() for s in trozos)
        acierto = coincidencia(texto, dicho)
        flojas += acierto < minimo
        mostrar(
            f"{f.stem:18} {acierto:.0%}  {dicho}",
            {"archivo": f.stem, "ruta": f.resolve().as_posix(), "coincidencia": round(acierto, 3), "guion": texto,
             "transcripcion": dicho, "idioma": codigo},
        )  # fmt: skip
    return 1 if flojas else 0


def _lector_de_huellas():
    """Devuelve una función que saca la huella de una voz con el codificador de hablante del modelo, el mismo que usa
    para copiar el timbre. Del archivo de pesos lee solo esa parte: carga en segundos."""
    pesos = MODELOS / "base-1.7B" / "model.safetensors"
    if not pesos.exists():
        raise Fallo(FALTAN_MODELOS)
    import librosa
    import torch
    from qwen_tts.core.models import modeling_qwen3_tts as qwen
    from qwen_tts.core.models.configuration_qwen3_tts import Qwen3TTSConfig
    from safetensors import safe_open

    red = qwen.Qwen3TTSSpeakerEncoder(Qwen3TTSConfig.from_pretrained(str(pesos.parent)).speaker_encoder_config).eval()
    with safe_open(str(pesos), "pt") as archivo:
        prefijo = "speaker_encoder."
        claves = [k for k in archivo.keys() if k.startswith(prefijo)]  # noqa: SIM118, no es un diccionario
        red.load_state_dict({k[len(prefijo) :]: archivo.get_tensor(k).float() for k in claves})

    def huella(audio: Path):
        y = torch.from_numpy(librosa.load(audio, sr=24000)[0]).unsqueeze(0)
        espectro = qwen.mel_spectrogram(
            y, n_fft=1024, num_mels=128, sampling_rate=24000, hop_size=256, win_size=1024, fmin=0, fmax=12000
        )
        with torch.no_grad():
            return red(espectro.transpose(1, 2))[0].numpy()

    return huella


def parecido(rutas: list[str], voz: str | None = None, minimo: float = 0.0) -> int:
    """Dice cuánto se parece cada toma a su grabación de referencia, de -1 a 1. Sirve para elegir entre semillas:
    a veces el modelo se aleja del timbre y la frase suena a otra persona.
    Todas las voces del modelo se parecen mucho entre sí, así que a cada huella se le resta el promedio de los
    hablantes del corpus y se compara lo que queda, que es lo propio de cada voz."""
    fichas = voces_registradas()
    pares = _pares_del_lote(rutas, voz, "--voz")
    if pares is None:
        if voz is None:
            raise Fallo("falta la voz: `python voces.py parecido carpeta --voz arf_09799`, o pasá un lote")
        pares = [(a, {}, voz) for r in rutas for a in _audios(r)]
    for hablante in {h for _, _, h in pares}:
        if hablante not in fichas or not (REF / f"{hablante}.wav").exists():
            raise Fallo(f"no tengo la grabación de referencia de «{hablante}». Voces: `python voces.py listar`")
    corpus = [REF / f"{h}.wav" for h, f in fichas.items() if f["origen"] == "corpus" and (REF / f"{h}.wav").exists()]
    if len(corpus) < 20:
        raise Fallo("para comparar hacen falta los hablantes del corpus: corré `python voces.py hablantes`")
    import numpy as np

    huella = _lector_de_huellas()
    centro = np.mean([huella(f) for f in corpus], axis=0)
    propia = {h: huella(REF / f"{h}.wav") - centro for h in {h for _, _, h in pares}}
    flojas = 0
    for f, _, hablante in pares:
        a, b = huella(f) - centro, propia[hablante]
        valor = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
        flojas += valor < minimo
        mostrar(
            f"{f.stem:18} {valor:5.2f}  con {hablante}",
            {"archivo": f.stem, "ruta": f.resolve().as_posix(), "voz": hablante, "parecido": round(valor, 3)},
        )
    return 1 if flojas else 0


# ---------------------------------------------------------------------------------------------------------------------
# Línea de órdenes


class _Ayuda(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, "uso: " if prefix is None else prefix)


class _Ordenes(argparse.ArgumentParser):
    def __init__(self, *args, **opciones):
        super().__init__(*args, add_help=False, formatter_class=_Ayuda, **opciones)
        self._positionals.title, self._optionals.title = "argumentos", "opciones"
        self.add_argument("-h", "--help", action="help", help="muestra esta ayuda")

    def error(self, message):
        for ingles, castellano in (
            (r"argument orden: invalid choice: '?([^' ]+)'? .*", r"no conozco la orden «\1»"),
            (r"the following arguments are required: (.*)", r"falta \1"),
            (r"unrecognized arguments: (.*)", r"sobra \1"),
        ):
            message = re.sub(ingles, castellano, message)
        self.print_usage(sys.stderr)
        print(f"Error: {message}. Ayuda: python {self.prog} --help", file=sys.stderr)
        raise SystemExit(2)


def _ordenes() -> argparse.ArgumentParser:
    titulo, pie = __doc__.partition("\n\n")[0], __doc__.rpartition("\n\n")[2]
    p = _Ordenes(prog="voces.py", description=titulo, epilog=pie)
    p.add_argument("--version", action="version", version=__version__, help="muestra la versión")
    sub = p.add_subparsers(dest="orden", metavar="orden", parser_class=_Ordenes)

    def orden(nombre, funcion, ayuda, con_json=True):
        o = sub.add_parser(nombre, help=ayuda, description=ayuda[0].upper() + ayuda[1:] + ".")
        o.set_defaults(funcion=funcion)
        if con_json:
            o.add_argument(
                "--json", action="store_true", help="un objeto JSON por línea por stdout; los avisos van a stderr"
            )
        return o

    orden("bajar", lambda a: bajar(), "baja los modelos, una sola vez (unos 7 GB)", False)
    orden("hablantes", lambda a: hablantes(), "arma las 44 referencias argentinas del corpus OpenSLR 61", False)
    o = orden(
        "agregar", lambda a: agregar(a.nombre, a.grabacion, a.texto), "suma tu propia voz desde una grabación", False
    )
    o.add_argument("nombre", help="cómo se va a llamar la voz, en una palabra")
    o.add_argument("grabacion", help="audio de 10 a 15 segundos (m4a, mp3, ogg, wav)")
    o.add_argument("texto", help="exactamente lo que dice la grabación")
    orden("listar", lambda a: listar(), "muestra las voces disponibles")
    o = orden("validar", lambda a: validar(a.lote), "revisa un lote sin cargar modelos y dice cuánto falta generar")
    o.add_argument("lote", help="archivo JSON con las voces y las frases")
    o = orden("generar", lambda a: generar(a.lote, a.rehacer), "genera los audios del lote que falten")
    o.add_argument("lote", help="archivo JSON con las voces y las frases")
    o.add_argument("--rehacer", action="store_true", help="vuelve a generar las tomas cuyo texto, voz o semilla cambió")
    o = orden("medir", lambda a: medir(a.rutas, a.texto, a.minimo), "acento, tono y ritmo de cada audio")
    o.add_argument(
        "rutas", nargs="+", help="un lote, o audios o carpetas que pueden ser relativas a la carpeta de salida"
    )
    o.add_argument("--texto", help="lo que dice el audio, para controlar el acento palabra por palabra sin un lote")
    o.add_argument(
        "--minimo",
        type=float,
        default=0.0,
        help="sale con 1 si en alguna toma sonó rioplatense una parte menor de sus «ll» e «y», de 0 a 1",
    )
    o = orden(
        "revisar",
        lambda a: revisar(a.ruta, a.guion, a.idioma, a.minimo),
        "transcribe cada audio y lo compara con el guion",
    )
    o.add_argument("ruta", help="un lote, o una carpeta o un audio")
    o.add_argument("guion", nargs="?", help="lo que tenía que decir, si no se pasa un lote")
    o.add_argument(
        "--idioma", default="es", help="código del idioma del audio cuando no se pasa un lote (por defecto, es)"
    )
    o.add_argument(
        "--minimo", type=float, default=0.0, help="sale con 1 si alguna coincidencia queda por debajo, de 0 a 1"
    )
    o = orden(
        "parecido",
        lambda a: parecido(a.rutas, a.voz, a.minimo),
        "dice cuánto se parece cada toma a su voz de referencia",
    )
    o.add_argument("rutas", nargs="+", help="un lote, o audios o carpetas junto con --voz")
    o.add_argument("--voz", help="hablante de referencia cuando no se pasa un lote")
    o.add_argument("--minimo", type=float, default=0.0, help="sale con 1 si algún parecido queda por debajo, de -1 a 1")
    return p


def main(argumentos: list[str] | None = None) -> int:
    global _json
    for flujo in (sys.stdout, sys.stderr):  # en Windows, una salida redirigida no acepta los símbolos de los sonidos
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    ordenes = _ordenes()
    pedido = ordenes.parse_args(argumentos)
    if not pedido.orden:
        ordenes.print_help(sys.stderr)
        return 2
    salida = sys.stdout
    try:
        if getattr(pedido, "json", False):
            # Las bibliotecas imprimen avisos por su cuenta: con --json van a stderr y por stdout sale solo JSON.
            _json, sys.stdout = salida, sys.stderr
        return pedido.funcion(pedido)
    except Fallo as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except SalidaCerrada:  # `| head` y parecidos: se corta sin traza, y lo ya generado queda anotado
        _apagar(salida)
        return 1
    except Exception:  # algo que el programa no esperaba, como quedarse sin memoria: se muestra entero
        import traceback

        traceback.print_exc()
        return 3
    finally:
        _json, sys.stdout = None, salida


if __name__ == "__main__":
    sys.exit(main())
