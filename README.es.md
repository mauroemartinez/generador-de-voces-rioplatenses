# Generador de voces rioplatenses

<p>
  <a href="README.md"><img src="https://raw.githubusercontent.com/mauroemartinez/mauroemartinez/main/assets/lang/en.svg" alt="English" height="30"></a>
  <a href="README.es.md"><img src="https://raw.githubusercontent.com/mauroemartinez/mauroemartinez/main/assets/lang/es-active.svg" alt="Español" height="30"></a>
</p>

> Voces argentinas que dicen «sherba» y no «hierba». Se generan en una PC común, sin pagar por minuto y sin mandar tus textos a ningún servicio.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3572A5?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.14-ee4c2c?logo=pytorch&logoColor=white)
[![licencia: Apache 2.0](https://img.shields.io/badge/licencia-Apache%202.0-blue.svg)](LICENSE)

[En simple](#en-simple) · [Cómo funciona](#cómo-funciona) · [Instalación](#instalación) · [Uso](#uso) · [Problemas](#problemas-que-encontramos) · [Límites](#límites) · [Agradecimientos](#agradecimientos)

![El modelo dice la hierba si se le describe el acento y la sherba si se le muestra](docs/preview-es.svg)

## En simple

Los modelos de voz abiertos hablan español, pero por lo general con acento de España o neutro. Pedirles «acento porteño» no alcanza: dicen «vos» y siguen pronunciando la «ll» de Madrid.

Este programa les muestra unos diez segundos de una persona argentina hablando. Con eso:

1. **Genera** cualquier texto con esa voz y ese acento.
2. **Mide** si el acento salió bien, mirando los sonidos y no las palabras.
3. **Revisa** que el audio diga lo que pedía el guion.

Podés usar hablantes de un corpus abierto o **tu propia voz**, grabada con el celular.

## Cómo funciona

| Paso | Herramienta | Qué hace |
|---|---|---|
| Referencia | [OpenSLR 61](https://www.openslr.org/61/) o tu grabación | Da la voz y el acento |
| Generar | [Qwen3-TTS 1.7B](https://github.com/QwenLM/Qwen3-TTS) | Escucha la referencia y dice el texto nuevo |
| Medir | [wav2vec2 de fonemas](https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft) y librosa | Lista los sonidos y calcula tono y ritmo |
| Revisar | [Whisper large-v3-turbo](https://github.com/SYSTRAN/faster-whisper) | Transcribe y compara con el guion |

### Qué probamos

| Método | «La yerba» | Resultado |
|---|---|---|
| Describir la voz | `laʎeɾβa` | Acento de España |
| Mostrar un hablante argentino | `laʃeɾβa` | Acento rioplatense en los 8 hablantes probados |
| Promediar la identidad de dos hablantes | `laʎeɾβa` en 2 de 4 mezclas | El acento se pierde: viaja en la grabación |

### Escuchalas

| Voz | Muestra | Hablante del corpus |
|---|---|---|
| Victoria | [victoria.mp3](muestras/victoria.mp3) | `arf_08784` |
| Julieta | [julieta.mp3](muestras/julieta.mp3) | `arf_06136` |
| Clara | [clara.mp3](muestras/clara.mp3) | `arf_03349` |
| Nicolás | [nicolas.mp3](muestras/nicolas.mp3) | `arm_07049` |
| Santiago | [santiago.mp3](muestras/santiago.mp3) | `arm_02484` |

Son voces sintéticas. Los nombres son inventados: el corpus es anónimo. Nadie grabó estas frases.

## Instalación

Hacen falta Python 3.12, unos 6 GB de RAM libres y 8 GB de disco. No hace falta placa de video. Probado en Windows 10 y 11.

```powershell
git clone https://github.com/mauroemartinez/generador-de-voces-rioplatenses.git
cd generador-de-voces-rioplatenses
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install torch==2.14.1 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
$env:PYTHONUTF8 = 1
```

Sin placa NVIDIA, cambiá `cu126` por `cpu` en la dirección de PyTorch: la descarga es mucho más chica.

## Uso

```powershell
python voces.py bajar                        # modelos, una sola vez
python voces.py hablantes                    # 44 referencias argentinas
python voces.py generar ejemplos/lote.json   # audios en datos/salida/
python voces.py medir ejemplo                # acento, tono y ritmo
```

En la salida de `medir`, `sh` cuenta los sonidos rioplatenses e `y` los de «hierba». Una frase con «ll» o «y» tiene que dar `sh` mayor que cero.

Para comparar un audio con su guion:

```powershell
python voces.py revisar datos/salida/ejemplo/yerba-el.wav "Yo llego a las siete. ¿Vos querés que lleve la yerba?"
```

### Con tu propia voz

Grabá entre 10 y 15 segundos en un lugar callado, hablando normal. Que tenga palabras con «ll» e «y», y alguna pregunta.

```powershell
python voces.py agregar mivoz grabacion.m4a "Exactamente lo que dijiste en la grabación."
```

Tu grabación y los audios quedan en `datos/`, que Git ignora. Para usar otra carpeta, definí `VOCES_DATOS`. Para tener los modelos aparte, `VOCES_MODELOS`. **Si la voz es de otra persona, pedile permiso.**

### El lote

Un archivo JSON con las voces y las frases. `semilla` es opcional: cambiarla da otra toma del mismo texto.

```json
{
  "voces": {"narradora": "arf_09799", "yo": "mivoz"},
  "tareas": [
    {"voz": "narradora", "archivo": "demo/hola", "texto": "Ya llegó la respuesta."},
    {"voz": "yo", "archivo": "demo/yerba", "texto": "¿Vos querés que lleve la yerba?", "semilla": 7}
  ]
}
```

### En otro idioma

El modelo también habla inglés, chino y otros idiomas. Sumá `idioma` a la frase:

```json
{"voz": "yo", "archivo": "demo/poema", "texto": "床前明月光，疑是地上霜。", "idioma": "Chinese", "solo_timbre": true}
```

La referencia contagia su acento. Con `solo_timbre`, el programa copia el color de la voz y no la forma de hablar: en chino pasó de sonidos equivocados a un verso bien dicho. En inglés, el acento argentino siguió; para eso sugerimos una referencia grabada en inglés.

### Los dos modos

El modelo viene en `bfloat16`, un formato de números que algunos procesadores resuelven solos y otros tienen que emular, mucho más lento. `generar` mira el procesador y elige:

| Modo | Para qué procesador | Cómo trabaja | Medido |
|---|---|---|---|
| `directo` | Con `bfloat16` propio, como un Ryzen 5 7600 | Usa el modelo tal como viene | 4 s por segundo de audio |
| `bloques` | Sin él, como un i7-1365U de notebook | Convierte cada bloque del modelo justo antes de usarlo, sin duplicar la memoria | unos 10 s por segundo de audio, más si la PC está en uso |

Para elegirlo a mano, definí `VOCES_MODO`:

```powershell
$env:VOCES_MODO = "bloques"
```

En una notebook, `$env:OMP_NUM_THREADS = 4` rindió más que usar todos los núcleos. En Windows, la pantalla queda prendida mientras genera, para que la PC no se suspenda.

## Problemas que encontramos

- **El control automático decía que estaba todo bien.** Un transcriptor escribe «yerba» aunque suene «hierba». Por eso se miden los sonidos.
- **El modelo a veces no corta y sigue balbuceando.** El programa limita la duración y prueba otra semilla, hasta cuatro veces.
- **Varias oraciones juntas salen pegadas.** Conviene generar una por archivo, probar varias semillas y unirlas con una pausa.
- **Algunas frases cortaban de golpe la última palabra, o arrancaban con un pedazo de otra.** `agregar` deja medio segundo de silencio al final de la grabación. Si igual una frase termina cortada, `generar` prueba otra semilla y se queda con la que mejor termina.
- **Una persona que dice «sho» salió diciendo «hierba».** El tramo elegido no tenía palabras con «ll» ni «y». Con otro tramo de la misma persona se arregló.
- **El ruido de fondo también se copia.** Conviene grabar en un lugar callado.
- **La referencia contagia el ánimo.** Un audio sorprendido hace que todo suene sorprendido.
- **Las marcas y siglas** conviene escribirlas como suenan.

## Límites

- Tarda entre 4 y 10 segundos o más por cada segundo de audio, según [el modo](#los-dos-modos). Sirve para videos y demos, no para conversar en vivo.
- Los números ayudan a descartar. La última palabra es de alguien que escuche.
- No hay control directo de la emoción.
- Si publicás audio hecho con hablantes de OpenSLR 61, sumá los [agradecimientos](#agradecimientos). Con tu propia grabación no aplica.

## Estructura

```
voces.py             el programa completo
ejemplos/lote.json   dos frases para probar
requirements.txt     dependencias con versión fija
docs/                imágenes de este README
muestras/            cinco voces para escuchar, CC BY-SA 4.0
datos/               modelos y audios, no se sube
```

## Agradecimientos

A las personas voluntarias de Buenos Aires que grabaron el corpus, y a quienes lo publicaron.

- **Corpus:** [Crowdsourced high-quality Argentinian Spanish speech data set, OpenSLR 61](https://www.openslr.org/61/). Copyright 2018, 2019 Google, Inc. Licencia [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Artículo:** Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://www.aclweb.org/anthology/2020.lrec-1.801), LREC 2020.
- **Cambios:** las muestras son frases nuevas, sintetizadas con Qwen3-TTS a partir de esas grabaciones, con el volumen ajustado. La de Nicolás está un 8 % más lenta.

Los autores del corpus no participan de este proyecto ni lo avalan.

Si usás una de estas voces, copiá esto junto a tu publicación:

> Voz sintetizada a partir de OpenSLR 61, © 2018, 2019 Google, Inc., CC BY-SA 4.0. https://www.openslr.org/61/ · https://creativecommons.org/licenses/by-sa/4.0/

## Licencia

El código está bajo [Apache 2.0](LICENSE). Los audios de `muestras/`, bajo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Los modelos y las grabaciones se bajan de su origen y tienen sus propias licencias.
