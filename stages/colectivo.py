
"""Etapa de comparación de experimentos."""

from statistics import fmean

import numpy as np
import pandas as pd

from models.experimento import Experimento
from models.resultado_analisis import ResultadoAnalisis
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline


class ComparacionExperimentos(
    EtapaPipeline[list[Experimento], ResultadoAnalisis]
):
    """Compara los indicadores de varios experimentos."""

    def ejecutar(
        self,
        experimentos: list[Experimento],
        contexto: ContextoPipeline,
    ) -> ResultadoAnalisis:
        """Reune los experimentos y sus resultados comparativos."""

        if not experimentos:
            raise ValueError("No se recibieron experimentos para comparar.")

        comparacion = self._comparar(experimentos)

        self._comparar_lab2(experimentos, contexto, comparacion)

        return ResultadoAnalisis(
            experimentos=experimentos,
            comparacion=comparacion
        )

    def _comparar(
        self,
        experimentos: list[Experimento]
    ) -> dict[str, float]:
        """Calcula indicadores comparables entre experimentos."""

        comparacion = {}
        densidades = []
        velocidades = []

        for exp in experimentos:

            individuales = list(
                exp.resultados_individuales.values()
            )

            if not individuales:
                raise ValueError(
                    f"{exp.nombre} no tiene resultados individuales."
                )

            for clave in ("densidad_media", "flujo_medio"):
                if clave not in exp.resultados_colectivos:
                    raise ValueError(
                        f"Falta {clave} en {exp.nombre}."
                    )

            # Promedios individuales del experimento
            velocidad_media = fmean(
                ind["velocidad_media"] for ind in individuales
            )

            distancia_media = fmean(
                ind["distancia_total"] for ind in individuales
            )

            tiempo_medio = fmean(
                ind["tiempo_total"] for ind in individuales
            )

            # Resultados obtenidos del analisis espacial
            densidad_media = exp.resultados_colectivos[
                "densidad_media"
            ]

            flujo_medio = exp.resultados_colectivos[
                "flujo_medio"
            ]

            # Guardar los indicadores del experimento
            prefijo = exp.nombre

            comparacion[f"{prefijo}_cantidad_peatones"] = float(
                len(individuales)
            )

            comparacion[f"{prefijo}_velocidad_media"] = velocidad_media
            comparacion[f"{prefijo}_densidad_media"] = densidad_media
            comparacion[f"{prefijo}_flujo_medio"] = flujo_medio
            comparacion[f"{prefijo}_distancia_media"] = distancia_media
            comparacion[f"{prefijo}_tiempo_medio"] = tiempo_medio

            densidades.append(densidad_media)
            velocidades.append(velocidad_media)

        # Relacion entre densidad y velocidad entre experimentos
        if len(densidades) >= 2:

            media_densidades = fmean(densidades)
            media_velocidades = fmean(velocidades)

            suma_cruzada = sum(
                (d - media_densidades) * (v - media_velocidades)
                for d, v in zip(densidades, velocidades)
            )

            suma_densidades = sum(
                (d - media_densidades) ** 2
                for d in densidades
            )

            suma_velocidades = sum(
                (v - media_velocidades) ** 2
                for v in velocidades
            )

            if suma_densidades > 0 and suma_velocidades > 0:

                correlacion = suma_cruzada / (
                    suma_densidades * suma_velocidades
                ) ** 0.5

                comparacion[
                    "correlacion_densidad_velocidad"
                ] = correlacion

        return comparacion

    def _comparar_lab2(self, experimentos, contexto, comparacion):
        """Reune los resultados de las etapas del Laboratorio 2."""
        ruta = contexto.ruta_salida
        flujo = pd.read_csv(ruta / "flujo_especifico.csv")
        metricas = self._leer_csv(ruta / "modelado" / "metricas_modelos.csv")
        parametros = self._leer_csv(ruta / "modelado" / "parametros_modelos.csv")
        filas = []

        for exp in experimentos:
            df = exp.observaciones
            rapidez = df["rapidez"].replace([np.inf, -np.inf], np.nan).dropna()
            q = flujo.loc[flujo["experimento"] == exp.nombre, "flujo_especifico"]
            q = q.replace([np.inf, -np.inf], np.nan)
            q1, q3 = rapidez.quantile([0.25, 0.75])
            fila = {
                "experimento": exp.nombre,
                "fps": exp.fps,
                "observaciones": len(df),
                "cantidad_peatones": len(exp.resultados_individuales),
                "cantidad_rapideces": len(rapidez),
                "rapidez_media_por_peaton": comparacion[f"{exp.nombre}_velocidad_media"],
                "rapidez_media_instantanea": rapidez.mean(),
                "rapidez_mediana": rapidez.median(),
                "rapidez_minima": rapidez.min(),
                "rapidez_maxima": rapidez.max(),
                "rapidez_varianza": rapidez.var(),
                "rapidez_desviacion": rapidez.std(),
                "rapidez_q1": q1,
                "rapidez_q3": q3,
                "rapidez_iqr": q3 - q1,
                "rapidez_p10": rapidez.quantile(0.10),
                "rapidez_p90": rapidez.quantile(0.90),
                "densidad_media_lab1": exp.resultados_colectivos["densidad_media"],
                "flujo_medio_lab1": exp.resultados_colectivos["flujo_medio"],
                "flujo_especifico_medio": q.mean(),
                "frames_flujo_especifico_valido": int(q.count()),
                "espaciamiento_medio_m": df["espaciamiento_10"].mean(),
                "pares_modelado": int(df["par_modelado_valido"].sum()),
            }
            # Los datos faltantes se conservan como NaN, no como cero.
            for modelo, nombres in (("lineal", ["a", "b"]),
                                    ("weidmann", ["v0", "T", "ell"])):
                for conjunto in ("ajuste", "evaluacion"):
                    datos = self._seleccionar_modelo(metricas, exp.nombre, modelo)
                    if not datos.empty:
                        datos = datos.loc[datos["conjunto"] == conjunto]
                    for indicador in ("observaciones", "mse", "rmse", "r2"):
                        fila[f"{indicador}_{modelo}_{conjunto}"] = (
                            datos.iloc[0][indicador] if not datos.empty else np.nan
                        )
                datos = self._seleccionar_modelo(parametros, exp.nombre, modelo)
                for nombre in nombres:
                    valor = datos.loc[datos["parametro"] == nombre] if not datos.empty else datos
                    fila[f"{modelo}_{nombre}"] = valor.iloc[0]["valor"] if not valor.empty else np.nan

            rmse_l = fila["rmse_lineal_evaluacion"]
            rmse_w = fila["rmse_weidmann_evaluacion"]
            n_l = fila["observaciones_lineal_evaluacion"]
            n_w = fila["observaciones_weidmann_evaluacion"]
            if not (np.isfinite(rmse_l) and np.isfinite(rmse_w) and n_l == n_w and n_l > 0):
                menor_rmse = "no_comparable"
            elif np.isclose(rmse_l, rmse_w, rtol=1e-9, atol=1e-12):
                menor_rmse = "empate"
            else:
                menor_rmse = "lineal" if rmse_l < rmse_w else "weidmann"
            fila["menor_rmse_evaluacion"] = menor_rmse
            filas.append(fila)
            print(f"  {exp.nombre}: menor RMSE de evaluacion = {menor_rmse}")

        resumen = pd.DataFrame(filas)
        resumen.to_csv(ruta / "comparacion_lab2.csv", index=False)

        # Correlaciones descriptivas entre promedios por experimento.
        columnas = ["rapidez_media_por_peaton", "rapidez_media_instantanea",
                    "densidad_media_lab1", "flujo_medio_lab1",
                    "flujo_especifico_medio", "espaciamiento_medio_m"]
        datos = resumen[columnas].replace([np.inf, -np.inf], np.nan)
        datos.corr(method="pearson", min_periods=3).to_csv(ruta / "correlaciones_lab2.csv")
        # Cantidad de experimentos que aportan a cada correlacion.
        presentes = datos.notna().astype(int)
        presentes.T.dot(presentes).to_csv(ruta / "correlaciones_n_lab2.csv")

    @staticmethod
    def _leer_csv(archivo):
        try:
            return pd.read_csv(archivo)
        except pd.errors.EmptyDataError:
            return pd.DataFrame()

    @staticmethod
    def _seleccionar_modelo(df, experimento, modelo):
        if df.empty:
            return df
        return df.loc[(df["experimento"] == experimento) & (df["modelo"] == modelo)]
