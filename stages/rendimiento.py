"""Compara el cálculo de distancia del Lab 1 y del Lab 2."""

from time import perf_counter
from statistics import median

import numpy as np
import pandas as pd

from models.experimento import Experimento
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline

class ComparacionRendimiento(EtapaPipeline[list[Experimento], list[Experimento]]):

    def ejecutar(self, experimentos, contexto):

        resultados = []

        for exp in experimentos:

            trayectorias = exp.trayectorias

            if not trayectorias:
                print(f"  {exp.nombre}: sin trayectorias para comparar")
                continue

            # Seleccionar los mismos peatones para ambos metodos.
            ids = [t.id_peaton for t in trayectorias]

            df = exp.observaciones[
                exp.observaciones["id_peaton"].isin(ids)
            ][["id_peaton", "frame", "x", "y"]].copy()

            # Primera ejecucion sin medir el tiempo.
            original = self._distancias_python(trayectorias)
            vectorizada = self._distancias_numpy(df, ids)

            # Comprobar consistencia numerica.
            consistentes = bool(np.allclose(
                original,
                vectorizada,
                rtol=1e-9,
                atol=1e-9
            ))

            error_maximo = float(np.max(np.abs(original - vectorizada)))

            tiempos_python = []
            tiempos_numpy = []

            # Realizar cinco mediciones por implementacion.
            for _ in range(5):

                inicio = perf_counter()

                self._distancias_python(trayectorias)

                tiempos_python.append(perf_counter() - inicio)

                inicio = perf_counter()

                self._distancias_numpy(df, ids)

                tiempos_numpy.append(perf_counter() - inicio)

            # Obtener tiempos representativos.
            tiempo_python = median(tiempos_python)
            tiempo_numpy = median(tiempos_numpy)

            aceleracion = tiempo_python / tiempo_numpy

            resultados.append({
                "experimento": exp.nombre,
                "observaciones": len(df),
                "peatones": len(ids),
                "repeticiones": 5,
                "tiempo_python_s": tiempo_python,
                "tiempo_numpy_s": tiempo_numpy,
                "aceleracion": aceleracion,
                "error_maximo_m": error_maximo,
                "resultados_consistentes": consistentes
            })

            print(
                f"  {exp.nombre}: "
                f"Python={tiempo_python:.6f} s, "
                f"NumPy={tiempo_numpy:.6f} s, "
                f"aceleracion={aceleracion:.4g}x, "
                f"consistentes={consistentes}"
            )

        # Exportar resultados de la comparacion.
        contexto.ruta_salida.mkdir(
            parents=True,
            exist_ok=True
        )

        pd.DataFrame(resultados).to_csv(
            contexto.ruta_salida / "rendimiento.csv",
            index=False
        )

        return experimentos

    def _distancias_python(self, trayectorias):

        """Utiliza la implementacion original del Lab 1."""

        return np.array([t.calcular_distancia_total() for t in trayectorias])

    def _distancias_numpy(self, df, ids):

        """Utiliza la implementacion vectorizada del Lab 2."""

        df = df.sort_values(["id_peaton", "frame"])

        diferencias = df.groupby("id_peaton")[
            ["x", "y"]
        ].diff()

        distancias = np.hypot(
            diferencias["x"],
            diferencias["y"]
        )

        totales = distancias.groupby(
            df["id_peaton"]
        ).sum()

        return totales.reindex(ids).to_numpy()