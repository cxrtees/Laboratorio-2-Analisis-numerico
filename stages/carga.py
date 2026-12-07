"""Etapa 1: carga de los archivos de datos.

Cada archivo .txt es un experimento. Formato de cada archivo:

    # framerate: 25.00
    # PersID  Frame  X  Y  Z
    1   98   4.6012   1.8909   1.7600

Las líneas que empiezan con '#' son comentarios.
Las columnas son: id del peatón, frame, x, y, z (z es opcional).
"""

import numpy as np
import pandas as pd

from models.experimento import Experimento
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline


class CargaExperimentos(EtapaPipeline[None, list[Experimento]]):

    def ejecutar(
        self,
        entrada: None,
        contexto: ContextoPipeline
    ) -> list[Experimento]:

        ruta = contexto.ruta_entrada

        if ruta.is_file():
            archivos = [ruta]
        else:
            archivos = sorted(ruta.glob("*.txt"))

        if not archivos:
            raise FileNotFoundError(
                f"No hay archivos .txt en '{ruta}'"
            )

        experimentos = [
            self._leer_archivo(a, contexto)
            for a in archivos
        ]

        for exp in experimentos:
            print(
                f"  {exp.nombre}: "
                f"{len(exp.observaciones)} observaciones, "
                f"fps={exp.fps}, "
                f"líneas descartadas={exp.lineas_descartadas}"
            )

        return experimentos

    def _leer_archivo(
        self,
        archivo,
        contexto: ContextoPipeline
    ) -> Experimento:

        fps = contexto.fps
        factor = 0.01 if contexto.unidad == "cm" else 1.0

        # Leer los FPS del encabezado.
        if fps is None:
            with open(archivo, encoding="utf-8") as f:
                for linea in f:
                    if linea.startswith("#") and "framerate" in linea:
                        fps = float(
                            linea.split(":", 1)[1].strip().split()[0]
                        )
                        break

                    if linea.strip() and not linea.startswith("#"):
                        break

        columnas = ["id_peaton", "frame", "x", "y", "z"]

        separador = "," if archivo.suffix.lower() == ".csv" else r"\s+"

        df = pd.read_csv(
            archivo,
            sep=separador,
            comment="#",
            header=None,
            names=columnas,
            index_col=False,
            dtype=str
        )

        cantidad_original = len(df)

        # Convertir las columnas a valores numericos.
        for columna in columnas:
            df[columna] = pd.to_numeric(
                df[columna],
                errors="coerce"
            )

        # Eliminar registros con datos obligatorios faltantes.
        obligatorias = ["id_peaton", "frame", "x", "y"]

        df = df.dropna(subset=obligatorias)

        # Eliminar valores infinitos.
        df = df[np.isfinite(df[obligatorias]).all(axis=1)].copy()

        # Los identificadores y frames deben ser enteros.
        df = df[
            (df["id_peaton"] % 1 == 0) &
            (df["frame"] % 1 == 0)
        ].copy()

        df[["id_peaton", "frame"]] = (
            df[["id_peaton", "frame"]].astype(int)
        )

        # Convertir coordenadas a metros.
        df[["x", "y", "z"]] = df[["x", "y", "z"]] * factor

        return Experimento(
            nombre=archivo.stem,
            fps=fps,
            lineas_descartadas=cantidad_original - len(df),
            observaciones=df
        )