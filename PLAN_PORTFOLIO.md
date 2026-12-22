# Plan para presentar el generador de voces rioplatenses en el portfolio

**Estado** · Pendiente de ejecución. Punto de partida en Git `2c96a98`.

**Objetivo** · Que quien visite el proyecto pueda escuchar cómo cambia la pronunciación de «yerba», ver cómo se midió y repetir la comparación en su PC.

El repositorio ya es público. Tiene cinco muestras con créditos, dos README y un ejemplo de generación por lote. De los tres métodos que describe el README, `voces.py` implementa la generación con una voz de referencia.

## Lo que necesito de vos, Mauro

**Para arrancar, alcanza con que me digas que retomemos el plan.** La IA puede empezar por la instalación, las pruebas y la página con las muestras actuales.

| Cuándo | Tu parte | Si no lo tenés a mano |
|---|---|---|
| Antes de repetir los experimentos | Si conservás los scripts, audios, guiones, parámetros o resultados de los 8 hablantes y las 4 mezclas, indicá dónde están. También sirve la ubicación de los modelos descargados. | La IA prepara una corrida nueva y la distingue de las observaciones originales. |
| Cuando estén listas las tomas | Escuchá el par de audios sin ver el método. Marcá en cuál oís «sherba», cuál te resulta más natural y si hay cortes o errores. Podés marcar «sin diferencia clara». | La comparación queda pendiente de tu escucha. |
| Antes de publicar | Revisá la vista previa, elegí las muestras finales y confirmá qué querés publicar en GitHub, Pages y la versión `v0.1.0`. | Los cambios quedan locales. |

No necesitás grabar tu voz, preparar el CSV, instalar paquetes a mano ni subir archivos.

## Lo que hace la IA

### 1. Dejar el proyecto listo para probar

- [ ] Revisar el estado de Git y trabajar en una rama nueva, preservando los cambios existentes.
- [ ] Probar una instalación limpia con Python 3.12 y CPU. Verificar la compatibilidad de Torch y TorchAudio. Documentar CUDA por separado si se prueba.
- [ ] Incluir Whisper con revisión fija en `bajar`, comprobar el uso posterior sin conexión y verificar la salida UTF-8 en Windows.
- [ ] Dar mensajes claros ante una voz desconocida, una ruta inválida, un lote incompleto o un audio vacío o en silencio.
- [ ] Evitar que una toma anterior se confunda con una nueva al cambiar el texto o la semilla. Avisar si el destino existe y ofrecer regeneración explícita.
- [ ] Mantener `voces.py` como programa principal. Extraer funciones pequeñas y probar el conteo de fonemas, la normalización, el límite de tokens y los casos de error sin descargar modelos. Configurar GitHub Actions.

### 2. Hacer reproducible la comparación

- [ ] Buscar los materiales disponibles y documentar qué se pudo recuperar. Antes de descargar modelos adicionales, revisar el espacio y estimar el tiempo de ejecución.
- [ ] Preparar en `experimentos/` los comandos para describir el acento, usar una referencia argentina y promediar dos identidades. Documentar qué se promedia y qué modelo usa cada método.
- [ ] Empezar con una frase común, por ejemplo «¿Vos querés que lleve la yerba?». Usar la misma configuración cuando sea posible y registrar las diferencias de modelo o voz que puedan afectar la comparación.
- [ ] Repetir la prueba con 8 hablantes y 4 mezclas. Si faltan los originales, identificar los nuevos casos. Conservar también fallos y reintentos.
- [ ] Exportar `experimentos/resultados.csv` con una fila por intento. Registrar método, modelo y revisión, referencias, frase, semilla efectiva, archivo, duración, tiempo de generación, fonemas, conteos de `sh` e `y` y estado.
- [ ] Verificar la pronunciación de «yerba» en particular. El conteo de toda la frase también puede incluir «lleve». Explicar que se evalúa un rasgo del acento y que la similitud de texto de `revisar` es una métrica distinta.

### 3. Mostrar lo que se escucha y lo que se midió

- [ ] Preparar una página estática para GitHub Pages con reproductores para las cinco muestras. Incluir guion verificado, conteos, créditos y cambios de edición de cada audio.
- [ ] Destacar dos tomas de la misma frase, una por descripción y otra por referencia. Preparar primero la escucha a ciegas para Mauro y después identificar cada método.
- [ ] Crear un gráfico por método con los resultados observados, el total de casos y los fallos. Enlazar el CSV y los comandos para reproducirlo.
- [ ] Actualizar ambos README con la comparación, un diagrama breve del proceso y los límites de la evidencia. Revisar las conclusiones si los nuevos resultados difieren de los originales.

### 4. Verificar y publicar con tu aprobación

- [ ] Probar el recorrido desde una instalación limpia hasta generar, medir y revisar un audio. Comprobar enlaces, reproducción en móvil y escritorio, créditos y exclusión de datos privados.
- [ ] Entregarte la vista previa local, el resumen de pruebas y la lista de archivos que se publicarían.
- [ ] Con tu aprobación, subir los cambios acordados, comprobar la ejecución de CI, activar Pages, revisar la descripción y los temas del repositorio y preparar la versión `v0.1.0`. Verificar los enlaces públicos.

## Para otra etapa

Evaluar si vale la pena ampliar a 44 hablantes × 5 frases × 3 semillas (660 tomas por método) y sumar un notebook de análisis. Decidirlo con el tiempo medido en la primera corrida y una pregunta concreta que justifique la ampliación.

## Cómo retomar

> Leé PLAN_PORTFOLIO.md y empezá por la etapa 1. Marcá lo que verifiques, dejá anotado lo pendiente y prepará una vista previa local antes de publicar.
