"""Punto de entrada"""

import argparse
from pathlib import Path
from typing import Sequence

from pipeline.contexto import ContextoPipeline
from pipeline.pipeline import Pipeline
from stages import (
    AnalisisEspacial,
    AnalisisIndividual,
    CargaExperimentos,
    ComparacionExperimentos,
    ExportacionResultados,
    PreparacionTrayectorias,
)
from stages.estadistica import AnalisisEstadistico
from stages.rendimiento import ComparacionRendimiento
from stages.espaciamiento import AnalisisEspaciamiento
from stages.modelado import ModeladoMatematico
from stages.visualizacion import VisualizacionCientifica


def crear_parser() -> argparse.ArgumentParser:
    """Crea el analizador de argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Pipeline inicial: Análisis de Trayectorias Peatonales."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("./data"),
        help="Archivo o directorio de entrada (por defecto: ./data).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("./results"),
        help="Directorio de salida (por defecto: ./results).",
    )
    parser.add_argument(
        "--fps",
        type=float,
        default=None,
        help="Frecuencia de muestreo del experimento, en cuadros por segundo. "
        "Si no se indica, se lee del encabezado de cada archivo.",
    )
    parser.add_argument(
        "--unidad",
        choices=["m", "cm"],
        default="m",
        help="Unidad de las coordenadas en los archivos (por defecto: m).",
    )
    return parser


def main(argumentos: Sequence[str] | None = None) -> int:
    """Configura y ejecuta las etapas del pipeline."""
    configuracion = crear_parser().parse_args(argumentos)
    contexto = ContextoPipeline(
        ruta_entrada=configuracion.input,
        ruta_salida=configuracion.output,
        fps=configuracion.fps,
        unidad=configuracion.unidad,
    )
    etapas = [
        CargaExperimentos(),        # 1. archivos -> list[Experimento]
        PreparacionTrayectorias(),  # 2. validar, agrupar y ordenar
        ComparacionRendimiento(),   # 3. comparación v1 vs versión vectorizada
        AnalisisIndividual(),       # 4. métricas por peatón
        AnalisisEstadistico(),      # 5. estadística, atípicos y suavizado
        AnalisisEspacial(),         # 6. zonas, densidad y flujo
        AnalisisEspaciamiento(),    # 7. analisis de vecinos
        ModeladoMatematico(),       # 8. Weidmann, analisis de residuos 
        VisualizacionCientifica(),  # 9. graficos y visualización
        ComparacionExperimentos(),  # 10. list[Experimento] -> ResultadoAnalisis
        ExportacionResultados(),    # 11. guardar archivos
    ]
    pipeline = Pipeline(etapas)

    print("Configuración seleccionada:")
    print(f"  Entrada: {contexto.ruta_entrada}")
    print(f"  Salida: {contexto.ruta_salida}")
    frecuencia = str(contexto.fps) if contexto.fps is not None else "no especificada"
    print(f"  Frecuencia (fps): {frecuencia}")

    if not contexto.ruta_entrada.exists():
        print(f"Error: la ruta de entrada '{contexto.ruta_entrada}' no existe.")
        return 1

    return 0 if pipeline.ejecutar(contexto) else 1


if __name__ == "__main__":
    raise SystemExit(main())
