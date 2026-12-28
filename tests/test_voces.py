"""Pruebas que corren sin modelos, sin PyTorch y sin audios descargados.

Revisan las cuentas (acento, guion, duración, finales cortados), el control del lote y la línea de órdenes.
La generación se prueba con un modelo de mentira que devuelve tomas armadas a mano.
"""

import contextlib
import json
import re
import subprocess
import sys
import types
import wave
from pathlib import Path

import numpy as np
import pytest

import voces
from experimentos import calibracion

RAIZ = Path(__file__).parent.parent
EJEMPLO = json.loads((RAIZ / "ejemplos" / "lote.json").read_text(encoding="utf-8"))


def lote(**cambios) -> dict:
    """Un lote válido de una tarea, con los cambios pedidos sobre la tarea."""
    tarea = {"voz": "ella", "archivo": "demo/hola", "texto": "Ya llegó la respuesta."} | cambios
    return {"voces": {"ella": "arf_00001"}, "tareas": [{k: v for k, v in tarea.items() if v is not None}]}


@pytest.fixture
def datos(tmp_path, monkeypatch):
    """Una carpeta de datos con dos hablantes del corpus y una voz propia, cada uno con un segundo de silencio."""
    monkeypatch.setattr(voces, "DATOS", tmp_path)
    monkeypatch.setattr(voces, "MODELOS", tmp_path / "modelos")
    monkeypatch.setattr(voces, "SALIDA", tmp_path / "salida")
    monkeypatch.setattr(voces, "REF", tmp_path / "salida" / "ref61")
    monkeypatch.setattr(voces, "REGISTRO", tmp_path / "salida" / "registro.jsonl")
    voces.REF.mkdir(parents=True)
    corpus = [
        {"hablante": "arf_00001", "genero": "mujer", "texto": "Ya llegó el taxi."},
        {"hablante": "arm_00002", "genero": "hombre", "texto": "La calle está llena de hoyos."},
    ]
    (tmp_path / "hablantes.json").write_text(json.dumps(corpus, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "propias.json").write_text(
        '[{"hablante": "mivoz", "texto": "Yo llego a las siete."}]', encoding="utf-8"
    )
    for nombre in ("arf_00001", "arm_00002", "mivoz"):
        with wave.open(str(voces.REF / f"{nombre}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(b"\0\0" * 24000)
    return tmp_path


def guardar(carpeta: Path, contenido) -> str:
    archivo = carpeta / "lote.json"
    archivo.write_text(contenido if isinstance(contenido, str) else json.dumps(contenido), encoding="utf-8")
    return str(archivo)


def correr(*argumentos: str) -> int:
    return voces.main(list(argumentos))


# --- El acento: qué sonidos cuentan ---


@pytest.mark.parametrize(
    "fonemas, esperado",
    [
        ("laʃeɾβa", (1, 0)),  # «la sherba», rioplatense
        ("laʒeɾβa", (0, 0)),  # dudosa: es la variante sonora rioplatense y también la «y» fuerte de Colombia
        ("laserβa", (0, 0)),  # sin el texto, una «s» puede ser cualquiera
        ("laʎeɾβa", (0, 1)),  # «la hierba», con la ll de España
        ("laʝeɾβa", (0, 1)),
        ("tʃau", (0, 0)),  # la «ch» no es yeísmo
        ("ʃoʎeɣo", (1, 1)),
        ("ola", (0, 0)),
    ],
)
def test_contar_acento(fonemas, esperado):
    assert voces.contar_acento(fonemas) == esperado


# --- El acento, palabra por palabra ---

FRASE = "¿Vos querés que lleve la yerba?"
# Lo que oyó el reconocedor en dos tomas de la misma voz: con la referencia completa y con solo el timbre.
COMPLETA, TIMBRE = "bohkedekiʃevileʃerba", "boːskerʲeskʌjevʲiɭajerva"


def clases(texto: str) -> str:
    return "".join(clase for clase, _ in voces.sonidos_del_texto(texto))


def test_sonidos_del_texto_marca_donde_se_nota_el_acento():
    assert clases(FRASE) == "boskereskeYebelaYerba"
    assert [palabra for _, palabra in voces.sonidos_del_texto(FRASE) if palabra] == ["lleve", "yerba"]
    # La «y» suelta y la del final de palabra son vocales. La hache es muda. «ch», «qu», «gu» y «rr» son un sonido.
    assert clases("Hoy hay guiso y churros, ¿quién quiere?") == "oiaigisoiCuroskienkiere"
    assert clases("Un show en Shanghái") == "unSouenSangai"  # el «sh» escrito va aparte: no es un sitio del acento
    assert clases("Deshacer el pingüino 3 veces") == "desaserelpinguinobeses"
    assert clases("床前明月光") == ""


def test_sonidos_oidos_separa_la_ch_y_saltea_las_marcas():
    assert voces.sonidos_oidos("tʃaʊ") == [("C", "tʃ"), ("a", "a"), ("u", "ʊ")]
    assert "".join(clase for clase, _ in voces.sonidos_oidos(TIMBRE)) == "boskereskaJebilaJerba"


@pytest.mark.parametrize(
    "texto, fonemas, esperado",
    [
        (FRASE, COMPLETA, [("lleve", "ʃ", True), ("yerba", "ʃ", True)]),
        (FRASE, TIMBRE, [("lleve", "j", False), ("yerba", "j", False)]),
        (
            FRASE,
            "bokeɾikisevilaɕerva",
            [("lleve", "s", True), ("yerba", "ɕ", True)],
        ),  # la «s» en el sitio de una «ll» es «sh»
        (FRASE, "boskeɾeskeʎeβelaʃeɾβa", [("lleve", "ʎ", False), ("yerba", "ʃ", True)]),
        # Un «sh» que está en otra palabra no suma: antes alcanzaba con que hubiera uno en cualquier lado.
        ("Vi un show en Shanghái y ya volví.", "biunʃowenʃaŋɡaiʃaβolβi", [("ya", "ʃ", True)]),
        ("Vi un show en Shanghái y ya volví.", "biunʃowenʃaŋɡaiʝaβolβi", [("ya", "ʝ", False)]),
        ("Vamos al shopping.", "bamosalʃopin", []),
        ("Muchas llaves y un llavero.", "mutʃasʃaβesjunʃaβeɾo", [("llaves", "ʃ", True), ("llavero", "ʃ", True)]),
        ("El llavero de la calle.", "eʎʃaβeɾoðelakaʃe", [("llavero", "ʃ", True), ("calle", "ʃ", True)]),
        (
            "Los reyes de mayo, con inyección.",
            "losreʃesðemaʃokonindʒeksjon",
            [("reyes", "ʃ", True), ("mayo", "ʃ", True), ("inyección", "ʒ", False)],
        ),
        ("Son 100 cajas y ya llegan.", "sonsjenkaxasiʃaʃeɣan", [("ya", "ʃ", True), ("llegan", "ʃ", True)]),
        ("Hoy el rey y la ley.", "ojelrejilalej", []),
        ("La calle", "lakae", [("calle", None, False)]),  # ahí no se oyó nada
        ("Ya llegó.", "", [("ya", None, False), ("llegó", None, False)]),
        ("", "ʃaʃa", []),
    ],
)
def test_acento_por_palabra(texto, fonemas, esperado):
    sitios = voces.acento_por_palabra(texto, fonemas)
    assert [(s["palabra"], s["sonido"], s["rioplatense"]) for s in sitios] == esperado
    assert all(s["dudoso"] == (s["sonido"] in ("ʒ", "ʑ")) for s in sitios)


@pytest.mark.parametrize("tanda", [1, 2])
def test_el_control_separa_argentinos_de_colombianos_y_peruanos(tanda):
    """Con lo que oyó el reconocedor en grabaciones de personas de verdad, sin volver a cargarlo."""
    audios = {f["frase"]: f for f in calibracion.leer(tanda)}
    tasa = {}
    for pais in calibracion.PAISES:
        sitios = [
            s["rioplatense"]
            for f in audios.values()
            if f["pais"] == pais
            for s in voces.acento_por_palabra(f["texto"], f["fonemas"])
        ]
        tasa[pais] = sum(sitios) / len(sitios)
    assert tasa["Argentina"] >= 0.7 and tasa["Colombia"] <= 0.05 and tasa["Perú"] <= 0.05


def test_la_segunda_tanda_no_repite_frases_ni_personas_de_otros_paises():
    primera, segunda = calibracion.leer(1), calibracion.leer(2)
    assert not {f["frase"] for f in primera} & {f["frase"] for f in segunda}
    de_afuera = [{f["hablante"] for f in tanda if f["pais"] != "Argentina"} for tanda in (primera, segunda)]
    assert not de_afuera[0] & de_afuera[1]


def test_colapsar_saca_repetidos_y_marcas():
    simbolo = {0: "<pad>", 1: "</s>", 5: "l", 7: "a"}
    assert voces.colapsar([0, 0, 5, 5, 5, 0, 7, 7, 1], simbolo) == ["l", "a"]
    # El mismo sonido dos veces, con una pausa en el medio, son dos sonidos.
    assert voces.colapsar([5, 0, 5], simbolo) == ["l", "l"]
    assert voces.colapsar([], simbolo) == []


# --- El guion: comparar lo dicho con lo pedido ---


def test_palabras_ignora_acentos_signos_y_mayusculas():
    assert voces.palabras("¡Hola! ¿Vos querés yerba?") == ["hola", "vos", "queres", "yerba"]
    assert voces.palabras("Ñandú, 3 veces") == ["nandu", "3", "veces"]
    assert voces.palabras("") == []


def test_palabras_separa_los_caracteres_chinos():
    assert voces.palabras("床前明月光，疑是地上霜。") == list("床前明月光疑是地上霜")


def test_coincidencia():
    assert voces.coincidencia("¿Vos querés que lleve la yerba?", "vos queres que lleve la yerba") == 1
    assert voces.coincidencia("床前明月光，疑是地上霜。", "床前明月光 疑是地上霜") == 1
    assert voces.coincidencia("Yo llego a las siete", "Yo llego a las seis") == 0.8  # cambió una palabra de cinco
    assert voces.coincidencia("床前明月光", "床前明月") < 1
    assert voces.coincidencia("hola", "chau") == 0


# --- La duración: cuánto puede durar una frase ---


def test_tope_tokens():
    assert voces.tope_tokens("a" * 14) == 47  # un segundo de texto: (1 × 1,8 + 2) × 12,5
    assert voces.tope_tokens("a" * 140) > voces.tope_tokens("a" * 14)
    assert voces.tope_tokens("床" * 4) == voces.tope_tokens("a" * 14)  # un carácter chino dura 3,5 letras
    assert voces.segundos_estimados("a" * 28) == 2


def tono(segundos=1.0, hz=24000):
    return np.sin(2 * np.pi * 220 * np.arange(int(hz * segundos)) / hz)


def test_final_db_distingue_un_final_cortado():
    hz = 24000
    cortado = tono()
    bien = tono() * np.concatenate([np.ones(hz - 4800), np.linspace(1, 0, 4800) ** 4])
    assert voces.final_db(cortado, hz) > -3  # termina sonando tan fuerte como el resto
    assert voces.final_db(bien, hz) < -24  # se apaga antes del final


# --- El modo: según el procesador ---


def test_elegir_modo():
    assert voces.elegir_modo(None, {}) == "bloques"
    assert voces.elegir_modo("", {"avx2": True}) == "bloques"
    assert voces.elegir_modo(None, {"avx512_bf16": True}) == "directo"
    assert voces.elegir_modo(None, {"amx_bf16": True}) == "directo"
    assert voces.elegir_modo("bloques", {"avx512_bf16": True}) == "bloques"
    assert voces.elegir_modo("directo", {}) == "directo"
    with pytest.raises(voces.Fallo, match="directo o bloques"):
        voces.elegir_modo("rapido", {})


# --- El lote ---


@pytest.mark.parametrize("ejemplo", sorted(p.name for p in (RAIZ / "ejemplos").glob("*.json")))
def test_los_ejemplos_del_repo_son_validos(ejemplo):
    contenido = json.loads((RAIZ / "ejemplos" / ejemplo).read_text(encoding="utf-8"))
    assert voces.validar_lote(contenido) == ([], [])
    jsonschema = pytest.importorskip("jsonschema")
    assert list(jsonschema.Draft202012Validator(ESQUEMA).iter_errors(contenido)) == []


def test_lote_valido_con_todas_las_opciones(datos):
    completo = lote(semilla=7, idioma="Chinese", solo_timbre=True, texto="床前明月光，疑是地上霜。")
    assert voces.validar_lote(completo, voces.voces_registradas()) == ([], [])


@pytest.mark.parametrize(
    "malo, pista",
    [
        ([], "objeto con «voces» y «tareas»"),
        ({"tareas": [{"voz": "a", "archivo": "x", "texto": "Hola."}]}, "«voces» tiene que ser"),
        ({"voces": {"a": ""}, "tareas": [{"voz": "a", "archivo": "x", "texto": "Hola."}]}, "«voces» tiene que ser"),
        ({"voces": {"a": "arf_00001"}}, "«tareas» tiene que ser"),
        ({"voces": {"a": "arf_00001"}, "tareas": []}, "«tareas» tiene que ser"),
        ({"voces": {"a": "arf_00001"}, "tareas": ["hola"]}, "tarea 1: tiene que ser un objeto"),
        (lote(voz=None), "falta «voz»"),
        (lote(voz="el"), "usa la voz «el», que no figura en «voces». Hay: ella"),
        (lote(archivo=None), "falta «archivo»"),
        (lote(archivo="../afuera"), "ruta simple dentro de la carpeta de salida"),
        (lote(archivo="/raiz/hola"), "ruta simple dentro de la carpeta de salida"),
        (lote(archivo="demo//hola"), "ruta simple dentro de la carpeta de salida"),
        (lote(archivo="demo\\hola"), "Para subcarpetas usá /"),
        (lote(archivo="C:/hola"), "no puede tener"),
        (lote(archivo="demo/hola.wav"), "va sin extensión"),
        (lote(texto=None), "falta «texto»"),
        (lote(texto="   "), "falta «texto»"),
        (lote(semilla="5"), "«semilla» tiene que ser un número entero"),
        (lote(semilla=-1), "«semilla» tiene que ser un número entero"),
        (lote(semilla=1.5), "«semilla» tiene que ser un número entero"),
        (lote(semilla=True), "«semilla» tiene que ser un número entero"),
        (lote(idioma="spanish"), "no conozco el idioma «spanish». Opciones: Spanish, English, Chinese"),
        (lote(idioma=["Spanish"]), "no conozco el idioma"),
        (lote(solo_timbre="si"), "«solo_timbre» tiene que ser true o false"),
    ],
)
def test_errores_del_lote(malo, pista):
    errores, _ = voces.validar_lote(malo)
    assert any(pista in e for e in errores), errores


def test_dos_tareas_no_pueden_pisar_el_mismo_archivo():
    repetido = lote()
    repetido["tareas"].append(repetido["tareas"][0] | {"archivo": "Demo/Hola"})  # en Windows es el mismo archivo
    errores, _ = voces.validar_lote(repetido)
    assert errores == ["tarea 2 (Demo/Hola): repite el archivo de la tarea 1, se generaría una sola"]


def test_el_lote_necesita_voces_que_existan(datos):
    disponibles = voces.voces_registradas()
    errores, _ = voces.validar_lote(lote() | {"voces": {"ella": "arf_99999"}}, disponibles)
    assert "que no está en los datos" in errores[0] and "python voces.py hablantes" in errores[0]
    (voces.REF / "arf_00001.wav").unlink()
    errores, _ = voces.validar_lote(lote(), disponibles)
    assert "falta la grabación de referencia de «arf_00001»" in errores[0]


@pytest.mark.parametrize(
    "tarea, aviso",
    [
        ({"semila": 7}, "no conozco la clave «semila», se ignora. ¿Quisiste «semilla»?"),
        ({"velocidad": 2}, "no conozco la clave «velocidad», se ignora"),
        ({"texto": "Son 3 cajas."}, "el texto tiene números"),
        ({"texto": "Llegó. Está acá. Vamos."}, "son varias oraciones"),
    ],
)
def test_avisos_del_lote(tarea, aviso):
    errores, avisos = voces.validar_lote(lote(**tarea))
    assert errores == [] and any(aviso in a for a in avisos), avisos


def test_avisos_que_no_van():
    assert voces.validar_lote(lote(texto="¡Dale! Ya llegó la respuesta."))[1] == []  # dos oraciones están bien
    con_voz_de_mas = lote() | {"voces": {"ella": "arf_00001", "el": "arm_00002"}, "$schema": "../lote.schema.json"}
    assert voces.validar_lote(con_voz_de_mas)[1] == ["la voz «el» no se usa en ninguna tarea"]


# --- Lo hecho no se repite, salvo que haya cambiado ---


def test_estado_de_una_toma():
    tarea = {"voz": "ella", "archivo": "demo/hola", "texto": "Ya llegó."}
    hecha = voces.receta(tarea, "arf_00001")
    assert hecha == {
        "hablante": "arf_00001",
        "texto": "Ya llegó.",
        "idioma": "Spanish",
        "solo_timbre": False,
        "semilla": 5,
    }
    assert voces.estado(tarea, "arf_00001", False, None) == "pendiente"
    assert voces.estado(tarea, "arf_00001", False, hecha) == "pendiente"
    assert voces.estado(tarea, "arf_00001", True, None) == "hecha"  # audios de antes del registro
    assert voces.estado(tarea, "arf_00001", True, hecha) == "hecha"
    assert voces.estado(tarea | {"semilla": 5, "idioma": "Spanish"}, "arf_00001", True, hecha) == "hecha"
    assert voces.estado(tarea | {"texto": "Ya llegué."}, "arf_00001", True, hecha) == "cambiada"
    assert voces.estado(tarea | {"semilla": 6}, "arf_00001", True, hecha) == "cambiada"
    assert voces.estado(tarea | {"solo_timbre": True}, "arf_00001", True, hecha) == "cambiada"
    assert voces.estado(tarea, "arm_00002", True, hecha) == "cambiada"


def test_el_registro_se_queda_con_la_ultima_toma_y_saltea_lineas_rotas(datos):
    voces.REGISTRO.write_text(
        '{"archivo": "demo/hola", "texto": "uno"}\nesto no es JSON\n{"sin": "archivo"}\n'
        '{"archivo": "demo/hola", "texto": "dos"}\n',
        encoding="utf-8",
    )
    assert voces._ultimas_tomas() == {"demo/hola": {"archivo": "demo/hola", "texto": "dos"}}


# --- La línea de órdenes ---


def test_validar_dice_cuanto_falta(datos, capsys):
    assert correr("validar", guardar(datos, lote())) == 0
    salida = capsys.readouterr().out
    assert "1 tareas. Faltan 1, ya están 0." in salida and "Sin errores." in salida


def test_validar_en_json(datos, capsys):
    assert correr("validar", guardar(datos, lote()), "--json") == 0
    resumen = json.loads(capsys.readouterr().out)
    assert resumen["valido"] is True and resumen["pendientes"] == 1 and resumen["hechas"] == 0
    assert resumen["audio_estimado_s"] == 1.6 and resumen["errores"] == []


def test_validar_un_lote_con_errores_sale_con_1(datos, capsys):
    assert correr("validar", guardar(datos, lote(voz="el", idioma="Klingon")), "--json") == 1
    resumen = json.loads(capsys.readouterr().out)
    assert resumen["valido"] is False and len(resumen["errores"]) == 2


def test_validar_un_json_roto_o_un_archivo_que_no_esta(datos, capsys):
    assert correr("validar", guardar(datos, '{"voces": ')) == 1
    assert "no es un JSON válido" in capsys.readouterr().out
    assert correr("validar", str(datos / "no-esta.json")) == 2
    assert "no encuentro el archivo" in capsys.readouterr().err


def test_validar_acepta_un_archivo_guardado_por_powershell(datos):
    archivo = datos / "lote.json"
    archivo.write_bytes(b"\xef\xbb\xbf" + json.dumps(lote()).encode("utf-8"))  # con marca de orden de bytes
    assert correr("validar", str(archivo)) == 0


def test_listar(datos, capsys):
    assert correr("listar") == 0
    filas = capsys.readouterr().out.splitlines()
    assert len(filas) == 3 and filas[0].startswith("arf_00001      corpus  mujer    1.0 s  Ya llegó el taxi.")
    assert correr("listar", "--json") == 0
    fichas = [json.loads(linea) for linea in capsys.readouterr().out.splitlines()]
    assert fichas[2] == {
        "hablante": "mivoz",
        "origen": "propia",
        "genero": None,
        "segundos": 1.0,
        "texto": "Yo llego a las siete.",
    }


def test_pedidos_mal_hechos_salen_con_2(datos, capsys):
    assert correr() == 2
    assert correr("medir", "no-existe") == 2
    assert correr("revisar", "no-existe") == 2  # falta el guion
    assert correr("parecido", "no-existe") == 2  # falta la voz
    assert correr("revisar", guardar(datos, lote()), "un guion") == 2  # con un lote, el guion sobra
    assert correr("medir", guardar(datos, lote()), "--texto", "Hola.") == 2  # y el texto también
    assert correr("medir", guardar(datos, lote())) == 2  # todavía no se generó ninguna toma
    assert correr("generar", guardar(datos, lote(voz="el"))) == 2  # no llega a cargar el modelo
    assert "usa la voz «el»" in capsys.readouterr().err
    for pedido in (["cantar"], ["generar"], ["validar", "a.json", "--rapido"]):
        with pytest.raises(SystemExit) as salida:
            voces.main(pedido)
        assert salida.value.code == 2
    errores = capsys.readouterr().err
    assert "no conozco la orden «cantar»" in errores and "falta lote" in errores and "sobra --rapido" in errores


def test_ayuda_y_version(capsys):
    for pedido in (["--help"], ["generar", "--help"], ["--version"]):
        with pytest.raises(SystemExit) as salida:
            voces.main(pedido)
        assert salida.value.code == 0
    salida = capsys.readouterr().out
    assert "uso: voces.py generar" in salida and voces.__version__ in salida
    assert all(orden in salida for orden in ORDENES)


def test_la_salida_redirigida_acepta_cualquier_letra(datos):
    """En Windows, una salida redirigida usa la página de códigos del sistema, que no tiene los símbolos de sonidos."""
    (datos / "propias.json").write_text('[{"hablante": "mivoz", "texto": "laʃeɾβa 床"}]', encoding="utf-8")
    entorno = {k: v for k, v in __import__("os").environ.items() if not k.startswith("PYTHON")}
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "voces.py"), "listar"],
        capture_output=True,
        env=entorno | {"VOCES_DATOS": str(datos)},
    )
    assert proceso.returncode == 0, proceso.stderr.decode("utf-8", "replace")
    assert "laʃeɾβa 床" in proceso.stdout.decode("utf-8")


def test_si_dejan_de_leer_la_salida_corta_sin_traza(datos):
    """Lo que pasa con `voces.py ... | head -1`: el lector se va y al programa le queda salida por escribir."""
    tareas = [{"voz": "nadie", "archivo": f"demo/{n}", "texto": "Hola."} for n in range(4000)]
    ruta = guardar(datos, {"voces": {"ella": "arf_00001"}, "tareas": tareas})
    entorno = {k: v for k, v in __import__("os").environ.items() if not k.startswith("PYTHON")}
    proceso = subprocess.Popen(
        [sys.executable, str(RAIZ / "voces.py"), "validar", ruta],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=entorno | {"VOCES_DATOS": str(datos)},
    )
    assert proceso.stdout.readline().startswith(b"Aviso: ")
    proceso.stdout.close()
    errores = proceso.stderr.read().decode("utf-8", "replace")
    assert proceso.wait(timeout=60) == 1
    assert errores == ""


# --- Generar, con un modelo de mentira ---


class ModeloDeMentira:
    """Devuelve las tomas que se le cargan, en orden, y anota con qué se lo llamó."""

    def __init__(self, tomas):
        self.tomas, self.pedidos, self.voces = list(tomas), [], []

    def create_voice_clone_prompt(self, **datos):
        self.voces.append(datos)
        return datos["ref_audio"]

    def generate_voice_clone(self, **pedido):
        self.pedidos.append(pedido)
        return [self.tomas.pop(0)], 24000


@pytest.fixture
def generador(datos, monkeypatch):
    """Arma `generar` con un modelo de mentira. Devuelve una función que lo carga con tomas."""
    semillas = []
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(manual_seed=semillas.append))
    escribir = lambda destino, audio, hz: Path(destino).write_bytes(np.asarray(audio, dtype="<f4").tobytes())  # noqa: E731
    monkeypatch.setitem(sys.modules, "soundfile", types.SimpleNamespace(write=escribir))

    def cargar(*tomas):
        modelo = ModeloDeMentira(tomas)
        monkeypatch.setattr(voces, "_cargar_modelo", lambda: (modelo, "bloques"))
        modelo.semillas = semillas
        return modelo

    return cargar


BUENA = tono(1.5) * np.concatenate([np.ones(24000), np.linspace(1, 0, 12000) ** 4])
CORTADA = tono(1.5)
SIN_CERRAR = tono(30)  # llegó al tope de duración: el modelo siguió de largo


def test_generar_guarda_el_audio_y_lo_anota(datos, generador, capsys):
    modelo = generador(BUENA)
    assert correr("generar", guardar(datos, lote(semilla=7)), "--json") == 0
    ficha = json.loads(capsys.readouterr().out)
    assert ficha["estado"] == "generada" and ficha["segundos"] == 1.5 and ficha["semilla_usada"] == 7
    assert ficha["intentos"] == 1 and ficha["final_db"] < -24
    assert Path(ficha["ruta"]) == (datos / "salida" / "demo" / "hola.wav").resolve()
    assert modelo.semillas == [7]
    assert modelo.pedidos[0]["text"] == "Ya llegó la respuesta." and modelo.pedidos[0]["language"] == "Spanish"
    assert modelo.pedidos[0]["max_new_tokens"] == voces.tope_tokens("Ya llegó la respuesta.")
    assert modelo.voces == [
        {"ref_audio": str(voces.REF / "arf_00001.wav"), "ref_text": "Ya llegó el taxi.", "x_vector_only_mode": False}
    ]
    anotada = json.loads(voces.REGISTRO.read_text(encoding="utf-8"))
    assert anotada["archivo"] == "demo/hola" and anotada["semilla"] == 7 and anotada["modo"] == "bloques"
    assert anotada["memoria_mb"] == ficha["memoria_mb"] == voces.memoria_maxima_mb() > 5


def test_generar_prueba_otra_semilla_si_la_frase_no_cierra_o_termina_cortada(datos, generador, capsys):
    modelo = generador(SIN_CERRAR, CORTADA, BUENA)
    assert correr("generar", guardar(datos, lote())) == 0
    salida = capsys.readouterr().out
    assert "no cerró la frase, pruebo otra semilla" in salida and "final cortado" in salida
    assert "Listo: 1 generadas, 0 ya estaban." in salida
    assert modelo.semillas == [5, 6, 7]
    anotada = json.loads(voces.REGISTRO.read_text(encoding="utf-8"))
    assert anotada["semilla"] == 5 and anotada["semilla_usada"] == 7 and anotada["intentos"] == 3


def test_generar_se_queda_con_la_toma_que_mejor_termina(datos, generador):
    apenas_cortada = tono(1.5) * np.concatenate([np.ones(34800), np.linspace(1, 0.2, 1200)])
    generador(CORTADA, apenas_cortada, CORTADA, CORTADA)
    assert correr("generar", guardar(datos, lote())) == 0
    anotada = json.loads(voces.REGISTRO.read_text(encoding="utf-8"))
    assert anotada["semilla_usada"] == 6 and anotada["intentos"] == 4 and -24 < anotada["final_db"] < -3


def test_generar_avisa_si_ninguna_toma_sirve(datos, generador, capsys):
    generador(SIN_CERRAR, SIN_CERRAR, SIN_CERRAR, SIN_CERRAR)
    assert correr("generar", guardar(datos, lote()), "--json") == 1
    salida = capsys.readouterr()
    assert json.loads(salida.out)["estado"] == "sin_resultado" and "sin resultado" in salida.err
    assert not (datos / "salida" / "demo" / "hola.wav").exists() and not voces.REGISTRO.exists()


def test_generar_no_repite_lo_hecho_ni_carga_el_modelo(datos, generador, capsys, monkeypatch):
    archivo = guardar(datos, lote())
    generador(BUENA)
    assert correr("generar", archivo) == 0
    monkeypatch.setattr(voces, "_cargar_modelo", lambda: pytest.fail("no hacía falta cargar el modelo"))
    capsys.readouterr()
    assert correr("generar", archivo) == 0
    assert "Listo: 0 generadas, 1 ya estaban." in capsys.readouterr().out


def test_generar_no_pisa_una_toma_si_cambio_el_texto_salvo_que_se_pida(datos, generador, capsys):
    generador(BUENA)
    assert correr("generar", guardar(datos, lote())) == 0
    original = (datos / "salida" / "demo" / "hola.wav").read_bytes()
    cambiado = guardar(datos, lote(texto="Ya llegó la otra respuesta."))
    modelo = generador(BUENA * 0.5)
    capsys.readouterr()
    assert correr("generar", cambiado) == 1
    assert "ya existe con otro texto, voz o semilla" in capsys.readouterr().out
    assert (datos / "salida" / "demo" / "hola.wav").read_bytes() == original and modelo.pedidos == []
    assert correr("validar", cambiado, "--json") == 0
    assert json.loads(capsys.readouterr().out)["cambiadas"] == 1
    assert correr("generar", cambiado, "--rehacer") == 0
    assert (datos / "salida" / "demo" / "hola.wav").read_bytes() != original
    assert correr("generar", cambiado) == 0  # ya quedó al día


def test_generar_usa_idioma_y_solo_timbre(datos, generador):
    modelo = generador(BUENA, BUENA)
    dos = lote(idioma="Chinese", solo_timbre=True, texto="床前明月光，疑是地上霜。")
    dos["tareas"].append({"voz": "ella", "archivo": "demo/chau", "texto": "Chau."})
    assert correr("generar", guardar(datos, dos)) == 0
    assert [p["language"] for p in modelo.pedidos] == ["Chinese", "Spanish"]
    assert [v["x_vector_only_mode"] for v in modelo.voces] == [True, False]  # una referencia por cada forma de copiar


# --- Medir, con un reconocedor de mentira ---


@pytest.fixture
def reconocedor(datos, monkeypatch):
    """Arma `medir` con un reconocedor de mentira. Devuelve una función que carga lo que va a oír en cada audio."""
    cola, letras = [], sorted(set(COMPLETA + TIMBRE + "ɾβɕʒtwŋ"))
    vocabulario = {"<pad>": 0} | {letra: n for n, letra in enumerate(letras, 1)}
    (voces.MODELOS / "fonemas").mkdir(parents=True)
    (voces.MODELOS / "fonemas" / "vocab.json").write_text(json.dumps(vocabulario), encoding="utf-8")

    def red(**entrada):
        ids = [i for letra in cola.pop(0) for i in (vocabulario[letra], 0)]  # con una marca entre sonido y sonido
        return types.SimpleNamespace(logits=np.eye(len(vocabulario))[ids][None])

    red.eval = lambda: red
    de_fabrica = lambda fabricado: types.SimpleNamespace(from_pretrained=lambda carpeta: fabricado)  # noqa: E731
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(no_grad=contextlib.nullcontext))
    monkeypatch.setitem(
        sys.modules,
        "transformers",
        types.SimpleNamespace(
            Wav2Vec2ForCTC=de_fabrica(red),
            Wav2Vec2FeatureExtractor=de_fabrica(lambda y, **opciones: {"input_values": y}),
        ),
    )
    efectos = types.SimpleNamespace(trim=lambda y, top_db: (y, None), split=lambda y, top_db: [(0, len(y))])
    monkeypatch.setitem(
        sys.modules,
        "librosa",
        types.SimpleNamespace(
            load=lambda archivo, sr: (np.ones(2 * sr), sr),  # dos segundos de voz, diga lo que diga el archivo
            effects=efectos,
            pyin=lambda y, **opciones: (np.array([200.0, np.nan, 220.0]),),
        ),
    )
    return lambda *oido: cola.extend(oido)


@pytest.fixture
def tres_tomas(datos, generador, capsys):
    """Un lote ya generado: la misma frase con la referencia completa y con solo el timbre, y un verso en chino."""
    tres = lote(texto=FRASE)
    tres["tareas"] += [
        {"voz": "ella", "archivo": "demo/timbre", "texto": FRASE, "solo_timbre": True},
        {"voz": "ella", "archivo": "demo/verso", "texto": "床前明月光。", "idioma": "Chinese", "solo_timbre": True},
    ]
    generador(BUENA, BUENA, BUENA)
    ruta = guardar(datos, tres)
    assert correr("generar", ruta) == 0
    capsys.readouterr()
    return ruta


def test_medir_controla_el_acento_de_cada_frase_del_lote(tres_tomas, reconocedor, capsys):
    reconocedor(COMPLETA, TIMBRE, "tʃwaŋ")
    assert correr("medir", tres_tomas, "--json") == 0
    hola, timbre, verso = (json.loads(linea) for linea in capsys.readouterr().out.splitlines())
    assert (hola["archivo"], hola["sh"], hola["y"], hola["esperados"], hola["rioplatenses"]) == ("hola", 2, 0, 2, 2)
    assert hola["segundos"] == 2.0 and hola["tono_hz"] == 210.0 and hola["fonemas"] == COMPLETA
    assert (timbre["sh"], timbre["y"], timbre["esperados"], timbre["rioplatenses"]) == (0, 0, 2, 0)
    assert timbre["sitios"] == [
        {"palabra": "lleve", "sonido": "j", "rioplatense": False, "dudoso": False},
        {"palabra": "yerba", "sonido": "j", "rioplatense": False, "dudoso": False},
    ]
    assert "esperados" not in verso and "sitios" not in verso  # el acento se controla en las frases en español


def test_medir_dice_en_que_palabra_fallo_y_sale_con_1_si_se_le_pide_un_minimo(tres_tomas, reconocedor, capsys):
    reconocedor(COMPLETA, TIMBRE, "tʃwaŋ")
    assert correr("medir", tres_tomas, "--minimo", "1") == 1
    hola, timbre, verso = capsys.readouterr().out.splitlines()
    assert hola.startswith("hola ") and hola.endswith(f"sh 2  y 0  acento 2 de 2  {COMPLETA}")
    assert timbre.endswith(f"sh 0  y 0  acento 0 de 2 (lleve «j», yerba «j»)  {TIMBRE}")
    assert verso.endswith("sh 0  y 0  tʃwaŋ")
    reconocedor(COMPLETA, "bokeɾikiʒevilaɕerva", "tʃwaŋ")
    assert correr("medir", tres_tomas, "--minimo", "0.5") == 0  # la mitad de los sitios alcanza
    assert "acento 1 de 2 (lleve «ʒ» dudosa)" in capsys.readouterr().out


def test_medir_un_audio_suelto_con_su_texto_o_sin_el(tres_tomas, reconocedor, capsys):
    reconocedor("laʃeɾβa", "laʃeɾβa", "lakae")
    assert correr("medir", "demo/hola.wav", "--texto", "La yerba.", "--json") == 0
    sitio = {"palabra": "yerba", "sonido": "ʃ", "rioplatense": True, "dudoso": False}
    assert json.loads(capsys.readouterr().out)["sitios"] == [sitio]
    assert correr("medir", "demo/hola.wav", "--json") == 0
    assert "esperados" not in json.loads(capsys.readouterr().out)  # sin texto no hay con qué comparar
    assert correr("medir", "demo/hola.wav", "--texto", "La calle.") == 0
    assert "acento 0 de 1 (calle sin sonido)" in capsys.readouterr().out


def test_medir_sin_los_modelos_explica_que_falta(tres_tomas, capsys):
    assert correr("medir", tres_tomas) == 2
    assert "faltan los modelos" in capsys.readouterr().err


# --- El esquema y la documentación dicen lo mismo que el programa ---

ORDENES = list(voces._ordenes()._subparsers._group_actions[0].choices)
ESQUEMA = json.loads((RAIZ / "lote.schema.json").read_text(encoding="utf-8"))


def test_el_esquema_coincide_con_el_programa():
    jsonschema = pytest.importorskip("jsonschema")
    tarea = ESQUEMA["properties"]["tareas"]["items"]
    assert list(tarea["properties"]) == list(voces.CLAVES_TAREA)
    assert tarea["properties"]["idioma"]["enum"] == list(voces.IDIOMAS)
    assert tarea["properties"]["semilla"]["default"] == voces.SEMILLA
    validador = jsonschema.Draft202012Validator(ESQUEMA)
    jsonschema.Draft202012Validator.check_schema(ESQUEMA)
    assert list(validador.iter_errors(EJEMPLO)) == []
    assert list(validador.iter_errors(lote(semilla=7, idioma="English", solo_timbre=True))) == []
    for malo in (
        lote(voz=None),
        lote(texto=""),
        lote(archivo="../afuera"),
        lote(archivo="demo/hola.WAV"),
        lote(archivo="demo\\hola"),
        lote(semilla=-1),
        lote(semilla="5"),
        lote(idioma="spanish"),
        lote(solo_timbre="si"),
        {"voces": {}, "tareas": []},
    ):
        assert list(validador.iter_errors(malo)), malo
        assert voces.validar_lote(malo)[0], malo


@pytest.mark.parametrize("documento", ["README.md", "README.es.md", "docs/reference.md"])
def test_la_documentacion_nombra_todas_las_ordenes(documento):
    texto = (RAIZ / documento).read_text(encoding="utf-8")
    assert [orden for orden in ORDENES if f"voces.py {orden}" not in texto] == []


def test_la_referencia_nombra_cada_opcion_y_cada_clave():
    referencia = (RAIZ / "docs" / "reference.md").read_text(encoding="utf-8")
    opciones = {
        o
        for accion in voces._ordenes()._subparsers._group_actions[0].choices.values()
        for o in accion._option_string_actions
    }
    faltan = [o for o in sorted(opciones) if o.startswith("--") and f"`{o}" not in referencia]
    faltan += [
        c
        for c in (*voces.CLAVES_TAREA, *voces.IDIOMAS, "VOCES_DATOS", "VOCES_MODELOS", "VOCES_MODO")
        if f"`{c}`" not in referencia
    ]
    assert faltan == []


def test_los_mensajes_que_cita_la_referencia_existen_en_el_programa():
    """La tabla de errores de la referencia copia mensajes del programa: si uno cambia, la tabla cambia con él."""
    referencia = (RAIZ / "docs" / "reference.md").read_text(encoding="utf-8")
    tabla = referencia.split("## When something fails")[1].split("\n## ")[0]
    mensajes = re.findall(r"^\| `([^`]+)` \|", tabla, flags=re.M)
    assert len(mensajes) >= 8
    programa = (RAIZ / "voces.py").read_text(encoding="utf-8")
    for mensaje in mensajes:
        for trozo in re.split(r"«[xy]»|-12", mensaje):  # «x», «y» y -12 son ejemplos de lo que cambia en cada caso
            assert trozo in programa, mensaje
