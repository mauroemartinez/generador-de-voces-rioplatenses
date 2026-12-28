"""¿Cuánto acierta `medir`? Lo prueba con personas de verdad, de las que se sabe cómo hablan.

  python experimentos/calibracion.py frases    sortea y baja las grabaciones
  python experimentos/calibracion.py medir     las pasa por el reconocedor (si se corta, sigue donde quedó)
  python experimentos/calibracion.py resumen   aciertos, falsos positivos y qué se oyó

Con --tanda 2 trabaja con la muestra de confirmación: frases que no estaban en la primera y, en Colombia y Perú,
también otras personas.

Las grabaciones argentinas (OpenSLR 61) tendrían que dar el sonido de «sherba». Las de Colombia (72) y Perú (73), del
mismo proyecto y grabadas igual, el de «hierba». El sorteo tiene semilla fija y no mira resultados.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import voces  # noqa: E402

PAISES = {  # país: (número de OpenSLR, prefijo, hablantes por género; None es todos)
    "Argentina": (61, "es_ar", None),
    "Colombia": (72, "es_co", 11),
    "Perú": (73, "es_pe", 11),
}
FRASES_POR_HABLANTE = 3
SEMILLAS = {1: 5, 2: 6}
AUDIOS = voces.DATOS / "calibracion"
# Qué sonidos se dan por rioplatenses. El vigente salió de mirar la tanda 1 y se confirmó con la 2.
CRITERIOS = {"anterior (ʃ ʒ ɕ ʑ)": set("ʃʒɕʑ"), "vigente (ʃ ɕ s)": set(voces.RIOPLATENSES)}
COLUMNAS = [
    "pais",
    "genero",
    "hablante",
    "frase",
    "texto",
    "segundos",
    "sitio",
    "palabra",
    "sonido",
    "fonemas",
]


def lista_de(tanda: int) -> Path:
    return AUDIOS / f"frases-{tanda}.json"


def resultados_de(tanda: int) -> Path:
    return Path(__file__).resolve().parent / f"calibracion-{tanda}.csv"


def sortear(
    lineas: dict[str, str], cuantos: int | None, azar: random.Random, usadas: frozenset[str] = frozenset()
) -> list[tuple[str, str, str]]:
    """Elige (hablante, frase, texto) entre las frases que tienen alguna «ll» o «y» consonante.
    `usadas` son las frases y las personas que no pueden volver a salir."""
    grupos = defaultdict(list)
    for clave, texto in sorted(lineas.items()):
        hablante = "_".join(clave.split("_")[:2])
        if clave in usadas or hablante in usadas:
            continue
        if 20 < len(texto) < 110 and any(palabra for _, palabra in voces.sonidos_del_texto(texto)):
            grupos[hablante].append((clave, texto))
    hablantes = sorted(h for h, frases in grupos.items() if len(frases) >= FRASES_POR_HABLANTE)
    if cuantos is not None:
        hablantes = sorted(azar.sample(hablantes, min(cuantos, len(hablantes))))
    return [(h, *frase) for h in hablantes for frase in azar.sample(grupos[h], FRASES_POR_HABLANTE)]


def _con_paciencia(pedido, intentos: int = 6):
    """Repite un pedido que falló por la red, esperando cada vez más: el servidor corta si se le pide seguido."""
    from remotezip import RemoteZipError

    for n in range(intentos):
        try:
            return pedido()
        except (OSError, RemoteZipError) as e:
            if n == intentos - 1:
                raise
            print(f"el servidor no respondió ({e}): espero {15 * 2**n} s", flush=True)
            time.sleep(15 * 2**n)


def frases(tanda: int) -> None:
    """Baja por rangos solo las grabaciones sorteadas, de a una."""
    from remotezip import RemoteZip

    AUDIOS.mkdir(parents=True, exist_ok=True)
    azar, lista, usadas = random.Random(SEMILLAS[tanda]), [], set()
    for f in leer(1) if tanda > 1 else []:
        usadas |= {f["frase"]} if f["pais"] == "Argentina" else {f["frase"], f["hablante"]}
    for pais, (numero, prefijo, cuantos) in PAISES.items():
        base = f"https://www.openslr.org/resources/{numero}/"
        for genero in ("female", "male"):
            indice = f"{base}line_index_{genero}.tsv"
            tsv = _con_paciencia(lambda url=indice: urllib.request.urlopen(url, timeout=60).read()).decode("utf-8")
            lineas = {x.split("\t")[0].strip(): x.split("\t")[-1].strip() for x in tsv.splitlines() if x}
            elegidas = sortear(lineas, cuantos, azar, frozenset(usadas))
            with _con_paciencia(lambda url=f"{base}{prefijo}_{genero}.zip": RemoteZip(url)) as z:
                rutas = {Path(n).stem: n for n in z.namelist() if n.endswith(".wav")}
                for hablante, frase, texto in elegidas:
                    destino = AUDIOS / f"{frase}.wav"
                    if not destino.exists():
                        destino.write_bytes(_con_paciencia(lambda z=z, ruta=rutas[frase]: z.read(ruta)))
                        time.sleep(0.5)
                    lista.append({"pais": pais, "genero": genero, "hablante": hablante, "frase": frase, "texto": texto})
            print(f"{pais} {genero}: {len(elegidas)} frases", flush=True)
    lista_de(tanda).write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")


def medir(tanda: int, hilos: int) -> None:
    """Una fila por cada «ll» o «y», con lo que se oyó ahí. Usa el mismo recorte y las mismas funciones que `medir`."""
    import librosa
    import torch
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC

    torch.set_num_threads(hilos)
    carpeta = voces.MODELOS / "fonemas"
    simbolo = {v: k for k, v in json.loads((carpeta / "vocab.json").read_text(encoding="utf-8")).items()}
    extractor, red = Wav2Vec2FeatureExtractor.from_pretrained(carpeta), Wav2Vec2ForCTC.from_pretrained(carpeta).eval()
    resultados = resultados_de(tanda)
    hechas = {f["frase"] for f in leer(tanda)} if resultados.exists() else set()
    lista = [t for t in json.loads(lista_de(tanda).read_text(encoding="utf-8")) if t["frase"] not in hechas]
    with resultados.open("a", encoding="utf-8", newline="") as salida:
        tabla = csv.DictWriter(salida, COLUMNAS, lineterminator="\n")
        if not hechas:
            tabla.writeheader()
        for n, t in enumerate(lista, 1):
            y, _ = librosa.effects.trim(librosa.load(AUDIOS / f"{t['frase']}.wav", sr=16000)[0], top_db=35)
            with torch.inference_mode():
                ids = red(**extractor(y, sampling_rate=16000, return_tensors="pt")).logits[0].argmax(-1).tolist()
            fonemas = "".join(voces.colapsar(ids, simbolo))
            for i, sitio in enumerate(voces.acento_por_palabra(t["texto"], fonemas), 1):
                tabla.writerow(
                    {**t, "segundos": round(len(y) / 16000, 2), "sitio": i, "palabra": sitio["palabra"],
                     "sonido": sitio["sonido"] or "", "fonemas": fonemas}
                )  # fmt: skip
            salida.flush()
            if n % 20 == 0 or n == len(lista):
                print(f"{n} de {len(lista)}", flush=True)


def leer(tanda: int) -> list[dict]:
    with resultados_de(tanda).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def intervalo(filas: list[dict], sonidos: set[str], vueltas: int = 2000) -> tuple[float, float]:
    """Intervalo del 95 % remuestreando personas enteras, porque las frases de una misma persona se parecen."""
    grupos = defaultdict(list)
    for f in filas:
        grupos[f["hablante"]].append(f["sonido"] in sonidos)
    personas, azar, tasas = list(grupos.values()), random.Random(SEMILLAS[1]), []
    for _ in range(vueltas):
        muestra = [x for persona in azar.choices(personas, k=len(personas)) for x in persona]
        tasas.append(sum(muestra) / len(muestra))
    tasas.sort()
    return tasas[int(vueltas * 0.025)], tasas[int(vueltas * 0.975)]


def resumen(tanda: int) -> None:
    todas = leer(tanda)
    for pais in PAISES:
        filas = [f for f in todas if f["pais"] == pais]
        if not filas:
            continue
        personas, audios = {f["hablante"] for f in filas}, {f["frase"] for f in filas}
        print(f"{pais}: {len(personas)} personas, {len(audios)} audios, {len(filas)} sitios")
        for nombre, sonidos in CRITERIOS.items():
            bien, (bajo, alto) = sum(f["sonido"] in sonidos for f in filas), intervalo(filas, sonidos)
            print(f"  {nombre}: {bien} de {len(filas)}, {bien / len(filas):.0%} (IC 95 %: {bajo:.0%} a {alto:.0%})")
        oidos = Counter(f["sonido"] or "nada" for f in filas).most_common()
        print("  se oyó: " + ", ".join(f"{sonido} {veces}" for sonido, veces in oidos))


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    orden = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    orden.add_argument("orden", choices=("frases", "medir", "resumen"))
    orden.add_argument("--hilos", type=int, default=2, help="hilos de CPU para medir (por defecto, 2)")
    orden.add_argument("--tanda", type=int, choices=(1, 2), default=1, help="qué muestra usar (por defecto, la 1)")
    pedido = orden.parse_args()
    if pedido.orden == "medir":
        medir(pedido.tanda, pedido.hilos)
    else:
        {"frases": frases, "resumen": resumen}[pedido.orden](pedido.tanda)


if __name__ == "__main__":
    main()
