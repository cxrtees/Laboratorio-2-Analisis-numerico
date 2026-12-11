# Laboratorio 2 — Análisis Numérico y Modelado de Dinámica Peatonal

Curso: Programación Científica. Extensión del pipeline del Laboratorio 1 para analizar trayectorias peatonales, comparar condiciones experimentales y ajustar modelos de espaciamiento–rapidez.

## Instalación y ejecución en Linux

Requisitos: Python 3.10 o superior, Git y soporte para entornos virtuales (`python3-venv` en Ubuntu/Debian).

```bash
git clone https://github.com/cxrtees/Laboratorio-2-Analisis-numerico.git
cd Laboratorio-2-Analisis-numerico
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --input ./data --output ./results/final --unidad m
```

Las dependencias son NumPy, Pandas, SciPy y Matplotlib. No se requieren notebooks ni ejecutar `graficos.py` para obtener las figuras del Laboratorio 2.

### Windows (PowerShell)

Desde la carpeta del repositorio:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --input ./data --output ./results/final --unidad m
```

### Argumentos

| Opción | Descripción | Valor predeterminado |
|---|---|---|
| `--input` | Archivo o carpeta con archivos TXT | `./data` |
| `--output` | Directorio de resultados | `./results` |
| `--fps` | Frecuencia común para todos los archivos; omitir para leer el encabezado individual | Automático |
| `--unidad` | Unidad espacial de entrada (`m` o `cm`) | `m` |

Para consultar la ayuda: `python main.py --help`.

## Datos

Los nueve experimentos `uni_corr_500_01` a `uni_corr_500_09` provienen del conjunto de flujo unidireccional en corredor del archivo de dinámica peatonal de Forschungszentrum Jülich ([fuente indicada en el Laboratorio 1](https://ped.fz-juelich.de/db/doku.php?id=corridor5)).

Formato: ID del peatón, frame, coordenadas X, Y y Z. Se utilizan X e Y para el movimiento en el plano; las coordenadas se convierten a metros cuando corresponde. Los encabezados indican 16 FPS, salvo el experimento 02, que indica 25 FPS. Para respetar esos metadatos, la ejecución conjunta no fuerza `--fps 16`. Esta diferencia respecto del enunciado se debe tener presente en las comparaciones.

Prueba pequeña, en Linux:

```bash
python main.py --input ./data_prueba/ejemplo_cm.txt --output ./results/prueba_pequena --fps 16 --unidad cm
```

Esta prueba no tiene suficientes peatones para modelar; los archivos correspondientes se consideran no aplicables.

## Arquitectura del pipeline

`main.py` coordina las etapas a través de `pipeline/`; las entidades del dominio se encuentran en `models/`.

| Etapa | Archivo en `stages/` |
|---|---|
| 1. Carga de experimentos | `carga.py` |
| 2. Validación y preparación de trayectorias | `preparacion.py` |
| 3. Comparación de rendimiento | `rendimiento.py` |
| 4. Análisis individual | `individual.py` |
| 5. Estadística y suavizado | `estadistica.py` |
| 6. Análisis espacial y flujo | `espacial.py` |
| 7. Espaciamiento local | `espaciamiento.py` |
| 8. Ajuste y evaluación matemática | `modelado.py` |
| 9. Visualización científica | `visualizacion.py` |
| 10. Comparación de experimentos | `colectivo.py` |
| 11. Exportación y verificación | `exportacion.py`, `registro_ejecucion.py` |

## Decisiones metodológicas

- Se descartan registros con campos obligatorios no numéricos, faltantes o no finitos, IDs o frames no enteros, frames negativos y duplicados ID–frame; se ordenan las observaciones y se contabilizan frames faltantes.
- Se calculan distancia euclidiana, rapidez por intervalo y aceleración tangencial con operaciones vectorizadas. La rapidez se asocia al punto medio temporal del intervalo. Los indicadores individuales conservan criterios del Laboratorio 1, como las detenciones con umbral de 0,1 m/s.
- La comparación de rendimiento usa cinco mediciones, medianas de tiempo y verificación numérica mediante `np.allclose`.
- Se exportan estadísticas descriptivas de rapidez instantánea, rapidez suavizada y medias individuales, además de estadísticas por peatón. La rapidez instantánea pondera observaciones, no personas. Los valores atípicos se marcan mediante 1,5 IQR y no se eliminan del análisis principal. La marca de rapidez superior a 3 m/s es un indicador exploratorio, no una prueba de imposibilidad física.
- La media móvil se aplica por peatón y experimento con ventanas de 4, 16 y 48 observaciones. La duración efectiva de cada ventana depende del FPS; 16 observaciones representan aproximadamente 1 s a 16 FPS y 0,64 s a 25 FPS.
- El mapa de calor usa celdas de 0,5 m y representa frecuencia acumulada de observaciones, no densidad instantánea.
- El espaciamiento se calcula con `cKDTree` a partir de los diez vecinos más próximos del mismo frame, excluyendo al propio peatón. No se usan fronteras periódicas. Se requieren al menos once personas en el frame; para modelar se usan rapideces de frames consecutivos asociadas a la posición final del intervalo, aproximación con un desfase de medio frame.
- Los modelos lineal y de Weidmann se ajustan mediante `scipy.optimize.curve_fit`. Se reserva el tramo temporal final para evaluación, con una separación de aproximadamente un segundo y una división nominal 80/20 por tiempo. Se calculan MSE, RMSE, R², residuos y errores estándar; los IC del 95 % son aproximados y pueden no ser válidos cerca de restricciones o con dependencia temporal.
- Para conservar la comparabilidad con el Laboratorio 1, la región de densidad es X en [-5, 5) m, Y en [0, 5) m (50 m²). Se usa el primer cruce de X=0 de cada trayectoria para el flujo total J; el flujo específico se calcula como q = densidad × rapidez media de la región. Las magnitudes tienen unidades diferentes y no se equiparan directamente.

## Resultados

El pipeline genera automáticamente:

| Archivo o carpeta | Contenido |
|---|---|
| `datos_procesados/` | Observaciones y variables derivadas |
| `individual.csv`, `experimentos.csv`, `zonas.csv` | Indicadores individuales y colectivos |
| `rendimiento.csv` | Comparación Python y NumPy |
| `estadistica/` | Estadísticas por experimento y peatón, atípicos, suavizado y series |
| `espaciamiento/` | Pares espaciamiento–rapidez y resumen |
| `modelado/` | Parámetros, métricas, separación temporal, predicciones, residuos y estados |
| `densidad_flujo.csv`, `flujo_especifico.csv` | Series colectivas |
| `comparacion_lab2.csv`, `correlaciones_lab2.csv`, `correlaciones_n_lab2.csv` | Comparación entre experimentos |
| `graficos/` | Trayectorias, histogramas, boxplot, series, mapas de calor, ajustes, residuos y flujo/densidad |
| `configuracion.json`, `resumen.json`, `verificacion_resultados.json` | Configuración, resumen y comprobación de archivos |

Para los nueve experimentos con ambos modelos ajustados, se esperan 113 archivos en la verificación. Esta comprobación verifica existencia y contenido no vacío, no validez científica. `results/` está excluido del control de versiones; los resultados de entrega se pueden adjuntar por separado.

## Diagnóstico complementario de valores extremos

Después de ejecutar el pipeline, opcionalmente:

```bash
python diagnostico_atipicos.py --results ./results/final --umbral 10
```

En PowerShell, usar `.\.venv\Scripts\python.exe` en lugar de `python` si no se activó el entorno. Se comparan los ajustes originales con reajustes que excluyen rapideces superiores a 10 m/s de los conjuntos de ajuste y evaluación, respetando la separación temporal. Este umbral exploratorio no modifica los datos originales ni sustituye los resultados principales. Los resultados se guardan en `results/final/diagnostico_atipicos_10/`.

## Limitaciones

Los saltos extremos de posición pueden dominar el error cuadrático. La rapidez instantánea incluye ruido del seguimiento; el suavizado pierde observaciones al comienzo de cada trayectoria. La frecuencia de muestreo distinta del experimento 02 y el uso de una región de medición fija deben considerarse al interpretar resultados. El espaciamiento local no incorpora un modelo de obstáculos y las estimaciones de incertidumbre no corrigen explícitamente la dependencia temporal. Las relaciones observadas no establecen causalidad.
