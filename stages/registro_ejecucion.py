"""Registro de configuración y comprobación de las exportaciones del Lab 2."""

import json
import platform
from datetime import datetime, timezone
from importlib.metadata import version

import pandas as pd


def registrar_ejecucion(resultados, contexto):
    """Registra las opciones de ejecución y revisa los archivos esperados."""
    # Leer las constantes de los módulos, sin duplicar sus valores.
    from stages.estadistica import VENTANAS, VENTANA_PRINCIPAL
    from stages.espaciamiento import K_VECINOS
    from stages.modelado import PROPORCION_AJUSTE, SEPARACION_SEGUNDOS
    from stages.visualizacion import CELDA_M, MAX_PUNTOS, MAX_TRAYECTORIAS

    ruta = contexto.ruta_salida
    experimentos = resultados.experimentos

    configuracion = {
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "entrada": str(contexto.ruta_entrada),
        "salida": str(ruta),
        "unidad_entrada": contexto.unidad,
        "unidad_coordenadas_procesadas": "m",
        "fps_configurado": contexto.fps,
        "python": platform.python_version(),
        "sistema": platform.system(),
        "bibliotecas": {
            nombre: version(nombre)
            for nombre in ("numpy", "pandas", "scipy", "matplotlib")
        },
        "parametros": {
            "ventanas_suavizado": list(VENTANAS),
            "ventana_principal": VENTANA_PRINCIPAL,
            "cantidad_vecinos": K_VECINOS,
            "proporcion_ajuste": PROPORCION_AJUSTE,
            "separacion_segundos": SEPARACION_SEGUNDOS,
            "celda_mapa_calor_m": CELDA_M,
            "max_puntos_por_muestra_grafica": MAX_PUNTOS,
            "max_trayectorias_graficadas": MAX_TRAYECTORIAS,
        },
        "experimentos": [
            {
                "nombre": exp.nombre,
                "fps_utilizado": float(exp.fps),
                "observaciones_validadas": len(exp.observaciones),
                "trayectorias": len(exp.trayectorias),
                "lineas_descartadas_carga": exp.lineas_descartadas,
            }
            for exp in experimentos
        ],
    }

    _guardar_json(ruta / "configuracion.json", configuracion)

    # Archivos comunes a toda la ejecución.
    esperados = [
        "configuracion.json",
        "individual.csv",
        "zonas.csv",
        "densidad_flujo.csv",
        "experimentos.csv",
        "resumen.json",
        "rendimiento.csv",
        "flujo_especifico.csv",
        "estadistica/estadisticas_rapidez.csv",
        "estadistica/estadisticas_peatones.csv",
        "estadistica/atipicos.csv",
        "estadistica/suavizado.csv",
        "estadistica/series_ejemplo.csv",
        "espaciamiento/resumen_espaciamiento.csv",
        "modelado/parametros_modelos.csv",
        "modelado/metricas_modelos.csv",
        "modelado/separacion_datos.csv",
        "modelado/estado_modelos.csv",
        "comparacion_lab2.csv",
        "correlaciones_lab2.csv",
        "correlaciones_n_lab2.csv",
        "graficos/03_boxplot_experimentos.png",
        "graficos/08_comparacion_experimentos.png",
    ]

    graficos = [
        "01_trayectorias.png",
        "02_histograma.png",
        "04_serie_temporal.png",
        "05_mapa_calor.png",
        "06_ajuste_modelos.png",
        "07_residuos.png",
        "08_flujo_densidad.png",
    ]

    for exp in experimentos:
        nombre = exp.nombre
        esperados.extend([
            f"datos_procesados/{nombre}.csv",
            f"espaciamiento/{nombre}.csv",
            f"modelado/predicciones_{nombre}.csv",
        ])
        esperados.extend(
            f"graficos/{nombre}/{grafico}" for grafico in graficos
        )

    # Los resultados de ajuste no son exigibles cuando el modelado
    # informó explícitamente que no existen suficientes datos.
    no_aplicables = {}
    insuficientes = set()
    ruta_estados = ruta / "modelado/estado_modelos.csv"
    if ruta_estados.is_file():
        try:
            estados = pd.read_csv(ruta_estados)
        except pd.errors.EmptyDataError:
            estados = pd.DataFrame()
        if {"experimento", "modelo", "estado"}.issubset(estados.columns):
            for exp in experimentos:
                filas = estados.loc[estados["experimento"] == exp.nombre]
                if (len(filas) == 1
                    and filas.iloc[0]["modelo"] == "ambos"
                    and filas.iloc[0]["estado"] == "datos insuficientes"):
                    insuficientes.add(exp.nombre)

    for nombre in sorted(insuficientes):
        for archivo in (
            f"modelado/predicciones_{nombre}.csv",
            f"graficos/{nombre}/06_ajuste_modelos.png",
            f"graficos/{nombre}/07_residuos.png",
        ):
            no_aplicables[archivo] = "Datos insuficientes para modelar"

    if experimentos and all(exp.nombre in insuficientes for exp in experimentos):
        for archivo in ("modelado/parametros_modelos.csv", "modelado/metricas_modelos.csv"):
            no_aplicables[archivo] = "Ningún experimento tiene datos suficientes para modelar"

    esperados = [archivo for archivo in esperados if archivo not in no_aplicables]

    # La comprobación es estructural; no valida los resultados científicos.
    presentes, faltantes, vacios = [], [], []
    for relativo in esperados:
        archivo = ruta / relativo
        if not archivo.is_file():
            faltantes.append(relativo)
            continue
        if archivo.stat().st_size == 0:
            vacios.append(relativo)
            continue
        if archivo.suffix == ".csv":
            with archivo.open(encoding="utf-8-sig") as f:
                if not f.readline().strip():
                    vacios.append(relativo)
                    continue
        presentes.append(relativo)

    verificacion = {
        "alcance": "Existencia y contenido no vacío; no valida valores ni cantidad de filas.",
        "archivos_esperados": len(esperados),
        "archivos_presentes": len(presentes),
        "exportacion_completa": not faltantes and not vacios,
        "presentes": presentes,
        "faltantes": faltantes,
        "vacios": vacios,
        "archivos_no_aplicables": len(no_aplicables),
        "no_aplicables": no_aplicables,
    }
    _guardar_json(ruta / "verificacion_resultados.json", verificacion)

    print(f"  Verificacion: {len(presentes)}/{len(esperados)} archivos esperados disponibles")
    if no_aplicables:
        print(f"  No aplicables: {len(no_aplicables)} archivos (datos insuficientes para modelar)")
    for archivo in faltantes:
        print(f"  Archivo faltante: {archivo}")
    for archivo in vacios:
        print(f"  Archivo vacio: {archivo}")


def _guardar_json(archivo, datos):
    with archivo.open("w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False, allow_nan=False)