"""Etapa de cálculo del espaciamiento local entre peatones."""

import numpy as np
import pandas as pd

from scipy.spatial import cKDTree

from models.experimento import Experimento
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline

K_VECINOS = 10

class AnalisisEspaciamiento(EtapaPipeline[list[Experimento], list[Experimento]]):

    def ejecutar(
        self,
        experimentos: list[Experimento],
        contexto: ContextoPipeline
    ) -> list[Experimento]:

        resumen = []

        ruta = contexto.ruta_salida / "espaciamiento"
        ruta.mkdir(parents=True, exist_ok=True)

        for exp in experimentos:

            df = self._calcular_espaciamiento(exp.observaciones)

            # Identificar pares validos para el modelado.
            df["par_modelado_valido"] = (
                np.isfinite(df["espaciamiento_10"]) &
                np.isfinite(df["rapidez"]) &
                np.isclose(df["delta_t"], 1 / exp.fps)
            )

            exp.observaciones = df

            # Seleccionar los pares de espaciamiento y rapidez.
            pares = df.loc[
                df["par_modelado_valido"],
                [
                    "id_peaton",
                    "frame",
                    "tiempo_rapidez",
                    "espaciamiento_10",
                    "rapidez"
                ]
            ].copy()

            pares.insert(0, "experimento", exp.nombre)

            # Exportar los datos destinados al modelado.
            pares.to_csv(ruta / f"{exp.nombre}.csv",index=False)

            cantidad_validas = int(
                df["espaciamiento_10"].notna().sum())

            espaciamiento_medio = (
                df["espaciamiento_10"].mean())

            resumen.append({
                "experimento": exp.nombre,
                "observaciones": len(df),
                "espaciamientos_validos": cantidad_validas,
                "espaciamientos_no_disponibles": (
                    len(df) - cantidad_validas
                ),
                "pares_modelado": len(pares),
                "espaciamiento_medio_m": espaciamiento_medio
            })

            print(
                f"  {exp.nombre}: "
                f"{cantidad_validas} espaciamientos validos, "
                f"{len(pares)} pares para modelado, "
                f"espaciamiento medio="
                f"{espaciamiento_medio:.4f} m"
            )

        pd.DataFrame(resumen).to_csv(
            ruta / "resumen_espaciamiento.csv",
            index=False
        )

        return experimentos

    def _calcular_espaciamiento(
        self,
        df: pd.DataFrame
    ) -> pd.DataFrame:

        # Obtener las coordenadas mediante NumPy.
        coordenadas = df[["x", "y"]].to_numpy(
            dtype=float
        )

        # Inicializar los resultados.
        espaciamiento = np.full(len(df), np.nan)

        vecinos = np.zeros(len(df), dtype=int)

        # Agrupar las observaciones por frame.
        grupos = df.groupby("frame", sort=False)

        for posiciones in grupos.indices.values():

            cantidad = len(posiciones)

            vecinos[posiciones] = cantidad - 1

            # Se necesitan al menos once peatones.
            if cantidad <= K_VECINOS:
                continue

            puntos = coordenadas[posiciones]

            # Construir el arbol espacial del frame.
            arbol = cKDTree(puntos)

            # Buscar los diez vecinos y el propio peaton.
            distancias, indices = arbol.query(
                puntos,
                k=K_VECINOS + 1
            )

            # Excluir al propio peaton de la busqueda.
            distancias[
                indices == np.arange(cantidad)[:, None]
            ] = np.inf

            # Seleccionar las diez distancias mas cercanas.
            cercanas = np.sort(
                distancias,
                axis=1
            )[:, :K_VECINOS]

            # Calcular el espaciamiento medio de cada peaton.
            espaciamiento[posiciones] = cercanas.mean(
                axis=1
            )

        df["vecinos_disponibles"] = vecinos
        df["espaciamiento_10"] = espaciamiento

        return df