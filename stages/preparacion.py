"""Etapa 2: validación, organización y reconstrucción de trayectorias."""

import math
import pandas as pd

from models.experimento import Experimento
from models.observacion import Observacion
from models.trayectoria import Trayectoria
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline



    
class PreparacionTrayectorias(EtapaPipeline[list[Experimento], list[Experimento]]):
    """Limpia las observaciones y arma una trayectoria por peatón."""

    def ejecutar(
        self,
        experimentos: list[Experimento],
        contexto: ContextoPipeline
    ) -> list[Experimento]:

        for exp in experimentos:

            # Validar la frecuencia de muestreo.
            if (
                exp.fps is None
                or not math.isfinite(exp.fps)
                or exp.fps <= 0
            ):
                raise ValueError(
                    f"{exp.nombre} requiere FPS válidos: use --fps"
                )

            cantidad_original = len(exp.observaciones)

            df = self._validar_observaciones(exp.observaciones)

            invalidas = cantidad_original - len(df)

            exp.observaciones = df
            exp.trayectorias = self._reconstruir_trayectorias(df)

            # Detectar frames faltantes por peaton.
            diferencias = df.groupby("id_peaton")["frame"].diff()

            faltantes = int(
                (diferencias - 1).clip(lower=0).sum()
            )

            print(
                f"  {exp.nombre}: "
                f"{invalidas} observaciones inválidas, "
                f"{len(exp.trayectorias)} trayectorias, "
                f"{faltantes} frames faltantes"
            )

        return experimentos

    def _validar_observaciones(
        self,
        df: pd.DataFrame
    ) -> pd.DataFrame:

        # Eliminar frames negativos.
        df = df[df["frame"] >= 0]

        # Eliminar observaciones duplicadas.
        df = df.drop_duplicates(
            subset=["id_peaton", "frame"],
            keep="first"
        )

        # Ordenar por peaton y frame.
        return df.sort_values(
            ["id_peaton", "frame"]
        ).reset_index(drop=True)

    def _reconstruir_trayectorias(
        self,
        df: pd.DataFrame
    ) -> list[Trayectoria]:

        trayectorias = []

        for id_peaton, grupo in df.groupby("id_peaton"):

            # Se necesitan al menos dos observaciones.
            if len(grupo) < 2:
                continue

            # Compatibilidad con los calculos del Laboratorio 1.
            observaciones = [
                Observacion(
                    int(f.id_peaton),
                    int(f.frame),
                    f.x,
                    f.y,
                    None if pd.isna(f.z) else f.z
                )
                for f in grupo.itertuples(index=False)
            ]

            trayectorias.append(
                Trayectoria(int(id_peaton), observaciones)
            )

        return trayectorias