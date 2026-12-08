"""Etapa de análisis individual de los experimentos."""

import numpy as np
import pandas as pd
from math import hypot

from models.experimento import Experimento
from models.trayectoria import Trayectoria
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline

UMBRAL_DETENCION = 0.1


class AnalisisIndividual(EtapaPipeline[list[Experimento], list[Experimento]]):
    """Calcula los indicadores de cada peatón."""

    def ejecutar(
        self,
        experimentos: list[Experimento],
        contexto: ContextoPipeline
    ) -> list[Experimento]:

        for experimento in experimentos:

            fps = experimento.fps

            # Calcular las variables de movimiento.
            df = self._calcular_cinematica(
                experimento.observaciones, fps
            )

            experimento.observaciones = df

            grupos = df.groupby("id_peaton")
            resultados = {}

            for trayectoria in experimento.trayectorias:

                grupo = grupos.get_group(
                    trayectoria.id_peaton
                )

                indicadores = self._calcular_indicadores(
                    grupo, fps
                )

                # Conservar la rapidez maxima del Lab 1.
                velocidades = self._velocidades(
                    trayectoria, fps
                )

                indicadores["velocidad_maxima_lab1"] = max(
                    v for _, _, v in velocidades
                )

                # Mantener el criterio de detenciones del Lab 1.
                detenciones = self._detectar_detenciones(
                    velocidades
                )

                tiempo_detenido = sum(
                    (fin - inicio) / fps
                    for inicio, fin in detenciones
                )

                tiempo_total = indicadores["tiempo_total"]

                indicadores["cantidad_detenciones"] = len(
                    detenciones
                )

                indicadores["tiempo_detenido"] = tiempo_detenido

                indicadores["porcentaje_detenido"] = (
                    100 * tiempo_detenido / tiempo_total
                    if tiempo_total > 0 else 0.0
                )

                resultados[trayectoria.id_peaton] = indicadores

            experimento.resultados_individuales = resultados

        return experimentos

    def _calcular_cinematica(
        self,
        df: pd.DataFrame,
        fps: float
    ) -> pd.DataFrame:

        if fps is None or not np.isfinite(fps) or fps <= 0:
            raise ValueError(
                "Los FPS deben ser positivos y finitos."
            )

        df = df.sort_values(
            ["id_peaton", "frame"]
        ).reset_index(drop=True)

        # Diferencias entre observaciones del mismo peaton.
        diferencias = df.groupby("id_peaton")[
            ["frame", "x", "y"]
        ].diff()

        # Intervalo temporal entre observaciones.
        df["delta_t"] = diferencias["frame"] / fps

        if (df["delta_t"] <= 0).any():
            raise ValueError(
                "Se encontraron intervalos temporales invalidos."
            )

        # Tiempo correspondiente a cada observacion.
        df["tiempo"] = df["frame"] / fps

        # Distancia euclidiana vectorizada.
        df["distancia"] = np.hypot(
            diferencias["x"],
            diferencias["y"]
        )

        # Rapidez entre observaciones consecutivas.
        df["rapidez"] = df["distancia"] / df["delta_t"]

        # Instante medio asociado a cada rapidez.
        df["tiempo_rapidez"] = (
            df["tiempo"] - df["delta_t"] / 2
        )

        # Diferencias entre rapideces consecutivas.
        grupos = df.groupby("id_peaton")

        delta_v = grupos["rapidez"].diff()
        delta_t_v = grupos["tiempo_rapidez"].diff()

        # Aceleracion tangencial.
        df["aceleracion_tangencial"] = (
            delta_v / delta_t_v.where(delta_t_v > 0)
        )

        # Instante asociado a la aceleracion.
        df["tiempo_aceleracion"] = (
            df["tiempo_rapidez"] - delta_t_v / 2
        )

        return df

    def _calcular_indicadores(
        self,
        grupo: pd.DataFrame,
        fps: float
    ) -> dict[str, float]:

        inicial = grupo.iloc[0]
        final = grupo.iloc[-1]

        distancia_total = float(
            grupo["distancia"].sum()
        )

        desplazamiento = float(
            np.hypot(
                final["x"] - inicial["x"],
                final["y"] - inicial["y"]
            )
        )

        tiempo_total = float(
            (final["frame"] - inicial["frame"]) / fps
        )

        return {
            "x_inicial": float(inicial["x"]),
            "y_inicial": float(inicial["y"]),

            "x_final": float(final["x"]),
            "y_final": float(final["y"]),

            "tiempo_total": tiempo_total,

            "distancia_total": distancia_total,

            "desplazamiento": desplazamiento,

            "velocidad_media": (
                distancia_total / tiempo_total
                if tiempo_total > 0 else 0.0
            ),

            "velocidad_maxima": float(
                grupo["rapidez"].max()
            ),

            "eficiencia": (
                desplazamiento / distancia_total
                if distancia_total > 0 else 0.0
            )
        }

    def _velocidades(
        self,
        trayectoria: Trayectoria,
        fps: float
    ) -> list[tuple[int, int, float]]:

        """Rapidez en ventanas del Lab 1."""

        obs = trayectoria.observaciones

        paso = min(
            max(1, int(fps)),
            len(obs) - 1
        )

        velocidades = []

        for i in range(len(obs) - paso):

            a = obs[i]
            b = obs[i + paso]

            dt = (b.frame - a.frame) / fps

            velocidades.append(
                (
                    a.frame,
                    b.frame,
                    hypot(b.x - a.x, b.y - a.y) / dt
                )
            )

        return velocidades

    def _detectar_detenciones(
        self,
        velocidades: list[tuple[int, int, float]]
    ) -> list[tuple[int, int]]:

        """Detecta detenciones con el criterio del Lab 1."""

        detenciones = []

        for frame_a, frame_b, velocidad in velocidades:

            if velocidad >= UMBRAL_DETENCION or frame_b <= frame_a:
                continue

            if detenciones and frame_a <= detenciones[-1][1]:

                inicio_anterior, fin_anterior = detenciones[-1]

                detenciones[-1] = (
                    inicio_anterior,
                    max(fin_anterior, frame_b)
                )

            else:
                detenciones.append((frame_a, frame_b))

        return detenciones