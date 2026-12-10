"""Etapa de ajuste, evaluación y validación de modelos matemáticos."""

import warnings

import numpy as np
import pandas as pd

from scipy.optimize import curve_fit, OptimizeWarning

from models.experimento import Experimento
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline


PROPORCION_AJUSTE = 0.8
SEPARACION_SEGUNDOS = 1.0


def modelo_lineal(s, a, b):
    return a + b * s


def modelo_weidmann(s, v0, T, ell):
    return -v0 * np.expm1((ell - s) / (v0 * T))


class ModeladoMatematico(
    EtapaPipeline[list[Experimento], list[Experimento]]
):

    def ejecutar(
        self,
        experimentos: list[Experimento],
        contexto: ContextoPipeline
    ) -> list[Experimento]:

        parametros = []
        metricas = []
        separaciones = []
        estados = []

        ruta = contexto.ruta_salida / "modelado"
        ruta.mkdir(parents=True, exist_ok=True)

        for exp in experimentos:

            df = exp.observaciones.loc[
                exp.observaciones["par_modelado_valido"],
                [
                    "id_peaton",
                    "frame",
                    "tiempo_rapidez",
                    "espaciamiento_10",
                    "rapidez"
                ]
            ].copy()

            df.insert(0, "experimento", exp.nombre)

            # Separar los datos antes de ajustar los modelos.
            ajuste, evaluacion = self._separar_datos(
                df, exp.fps
            )

            separaciones.append({
                "experimento": exp.nombre,
                "pares_totales": len(df),
                "datos_ajuste": len(ajuste),
                "datos_evaluacion": len(evaluacion),
                "datos_separacion": (
                    len(df) - len(ajuste) - len(evaluacion)
                ),
                "ultimo_frame_ajuste": ajuste["frame"].max(),
                "primer_frame_evaluacion": evaluacion["frame"].min()
            })

            # Comprobar que existan datos suficientes.
            if (
                len(ajuste) < 4
                or len(evaluacion) == 0
                or ajuste["espaciamiento_10"].nunique() < 3
            ):
                print(f"  {exp.nombre}: datos insuficientes para modelar")

                estados.append({
                    "experimento": exp.nombre,
                    "modelo": "ambos",
                    "estado": "datos insuficientes"
                })

                continue

            s_ajuste = ajuste["espaciamiento_10"].to_numpy()
            v_ajuste = ajuste["rapidez"].to_numpy()

            ajuste["conjunto"] = "ajuste"
            evaluacion["conjunto"] = "evaluacion"

            predicciones = pd.concat(
                [ajuste, evaluacion],
                ignore_index=True
            )

            modelos = [
                ("lineal", modelo_lineal, ["a", "b"]),
                ("weidmann", modelo_weidmann, ["v0", "T", "ell"])
            ]

            for nombre, funcion, nombres_parametros in modelos:

                try:

                    valores, covarianza, limites, advertencia = (
                        self._ajustar_modelo(
                            nombre, funcion, s_ajuste, v_ajuste
                        )
                    )

                except (RuntimeError, ValueError) as error:

                    print(f"  {exp.nombre} - {nombre}: {error}")

                    estados.append({
                        "experimento": exp.nombre,
                        "modelo": nombre,
                        "estado": str(error)
                    })

                    continue

                estados.append({
                    "experimento": exp.nombre,
                    "modelo": nombre,
                    "estado": "ajustado",
                    "advertencia_covarianza": advertencia
                })

                # Calcular incertidumbre de los parametros.
                parametros.extend(
                    self._calcular_incertidumbre(
                        exp.nombre,
                        nombre,
                        nombres_parametros,
                        valores,
                        covarianza,
                        limites,
                        advertencia
                    )
                )

                # Obtener predicciones y residuos.
                predicciones[f"prediccion_{nombre}"] = funcion(
                    predicciones["espaciamiento_10"].to_numpy(),
                    *valores
                )

                predicciones[f"residuo_{nombre}"] = (
                    predicciones["rapidez"] -
                    predicciones[f"prediccion_{nombre}"]
                )

                # Evaluar ambos conjuntos por separado.
                for conjunto, grupo in predicciones.groupby("conjunto"):

                    indicadores = self._calcular_metricas(
                        grupo["rapidez"].to_numpy(),
                        grupo[f"prediccion_{nombre}"].to_numpy()
                    )

                    metricas.append({
                        "experimento": exp.nombre,
                        "modelo": nombre,
                        "conjunto": conjunto,
                        **indicadores
                    })

                    if conjunto == "evaluacion":
                        print(
                            f"  {exp.nombre} - {nombre}: "
                            f"RMSE={indicadores['rmse']:.4f}, "
                            f"R2={indicadores['r2']:.4f}"
                        )

            predicciones.to_csv(
                ruta / f"predicciones_{exp.nombre}.csv",
                index=False
            )

        pd.DataFrame(parametros).to_csv(
            ruta / "parametros_modelos.csv",
            index=False
        )

        pd.DataFrame(metricas).to_csv(
            ruta / "metricas_modelos.csv",
            index=False
        )

        pd.DataFrame(separaciones).to_csv(
            ruta / "separacion_datos.csv",
            index=False
        )

        pd.DataFrame(estados).to_csv(
            ruta / "estado_modelos.csv",
            index=False
        )

        return experimentos

    def _separar_datos(self, df, fps):

        frames = np.sort(df["frame"].unique())

        if len(frames) < 2:
            return df.iloc[0:0].copy(), df.iloc[0:0].copy()

        posicion = int(len(frames) * PROPORCION_AJUSTE)
        frame_corte = frames[posicion]

        separacion = int(np.ceil(SEPARACION_SEGUNDOS * fps))

        ajuste = df.loc[
            df["frame"] < frame_corte - separacion
        ].copy()

        evaluacion = df.loc[
            df["frame"] >= frame_corte
        ].copy()

        return ajuste, evaluacion

    def _ajustar_modelo(self, nombre, funcion, s, v):

        if nombre == "lineal":

            iniciales = [0.0, 1.0]

            limites = (
                [-np.inf, -np.inf],
                [np.inf, np.inf]
            )

        else:

            espaciamiento_minimo = float(np.min(s))

            if espaciamiento_minimo <= 0:
                raise ValueError(
                    "Espaciamiento minimo no positivo."
                )

            iniciales = [
                np.clip(np.percentile(v, 90), 0.1, 4.9),
                0.8,
                min(0.3, espaciamiento_minimo / 2)
            ]

            limites = (
                [0.05, 0.01, 0.0],
                [5.0, 10.0, espaciamiento_minimo]
            )

        with warnings.catch_warnings(record=True) as avisos:

            warnings.simplefilter("always", OptimizeWarning)

            valores, covarianza = curve_fit(
                funcion,
                s,
                v,
                p0=iniciales,
                bounds=limites,
                maxfev=3000
            )

        advertencia = any(
            issubclass(aviso.category, OptimizeWarning)
            for aviso in avisos
        )

        return valores, covarianza, limites, advertencia

    def _calcular_metricas(self, observados, predichos):

        residuos = observados - predichos

        mse = np.mean(residuos ** 2)
        rmse = np.sqrt(mse)

        suma_residuos = np.sum(residuos ** 2)

        suma_total = np.sum(
            (observados - np.mean(observados)) ** 2
        )

        # R2 requiere variabilidad en los datos observados.
        r2 = (
            1 - suma_residuos / suma_total
            if not np.allclose(
                observados,
                observados[0],
                rtol=1e-12,
                atol=1e-12
            )
            else np.nan
        )

        return {
            "observaciones": len(observados),
            "mse": mse,
            "rmse": rmse,
            "r2": r2,
            "predicciones_negativas": int(
                (predichos < 0).sum()
            )
        }

    def _calcular_incertidumbre(
        self,
        experimento,
        modelo,
        nombres,
        valores,
        covarianza,
        limites,
        advertencia
    ):

        resultados = []

        diagonal = np.diag(covarianza)

        covarianza_valida = (
            np.isfinite(covarianza).all()
            and (diagonal >= 0).all()
            and not advertencia
        )

        cerca_limite = (
            np.isclose(valores, limites[0], rtol=1e-4, atol=1e-6)
            |
            np.isclose(valores, limites[1], rtol=1e-4, atol=1e-6)
        )

        intervalos_validos = (
            covarianza_valida and not cerca_limite.any()
        )

        for i, parametro in enumerate(nombres):

            valor = valores[i]

            error = (
                np.sqrt(diagonal[i])
                if covarianza_valida
                else np.nan
            )

            resultados.append({
                "experimento": experimento,
                "modelo": modelo,
                "parametro": parametro,
                "valor": valor,
                "error_estandar": error,
                "ic95_inferior": (
                    valor - 1.96 * error
                    if intervalos_validos else np.nan
                ),
                "ic95_superior": (
                    valor + 1.96 * error
                    if intervalos_validos else np.nan
                ),
                "limite_inferior": limites[0][i],
                "limite_superior": limites[1][i],
                "cerca_limite": bool(cerca_limite[i]),
                "ic95_calculado": bool(intervalos_validos)
            })

        return resultados