"""Etapa de estadística descriptiva, valores atípicos y suavizado de la rapidez."""

import numpy as np
import pandas as pd

from models.experimento import Experimento
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline

VENTANAS = [4, 16, 48]
VENTANA_PRINCIPAL = 16
RAPIDEZ_MAXIMA_FISICA = 3.0


class AnalisisEstadistico(EtapaPipeline[list[Experimento], list[Experimento]]):
    """Calcula indicadores de la rapidez, marca atípicos y suaviza las series."""

    def ejecutar(self, experimentos: list[Experimento], contexto: ContextoPipeline) -> list[Experimento]:
        estadisticas = []
        estadisticas_peatones = []
        atipicos = []
        suavizado = []
        series = []

        for exp in experimentos:
            df = self._suavizar(exp.observaciones)
            df = self._marcar_atipicos(df)
            exp.observaciones = df

            por_peaton = pd.Series(
                [r["velocidad_media"] for r in exp.resultados_individuales.values()]
            )

            estadisticas.append(self._describir(exp.nombre, "instantanea", df["rapidez"]))
            estadisticas.append(
                self._describir(exp.nombre, f"suavizada_k{VENTANA_PRINCIPAL}", df[f"rapidez_k{VENTANA_PRINCIPAL}"])
            )
            estadisticas.append(self._describir(exp.nombre, "media_por_peaton", por_peaton))

            for id_peaton, grupo in df.groupby("id_peaton"):
                fila_peaton = self._describir(exp.nombre, "instantanea", grupo["rapidez"])
                estadisticas_peatones.append({"id_peaton": id_peaton, **fila_peaton})

            atipicos.append(self._resumen_atipicos(exp.nombre, df))
            suavizado.append(self._resumen_suavizado(exp.nombre, df))
            series.append(self._serie_ejemplo(exp.nombre, df))

            fila = estadisticas[-3]
            print(f"  {exp.nombre}: rapidez media={fila['media']:.3f} m/s, "
                  f"mediana={fila['mediana']:.3f} m/s, atípicos={atipicos[-1]['porcentaje_atipicos']:.2f}%")

        ruta = contexto.ruta_salida / "estadistica"
        ruta.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(estadisticas).to_csv(ruta / "estadisticas_rapidez.csv", index=False)
        pd.DataFrame(estadisticas_peatones).to_csv(ruta / "estadisticas_peatones.csv", index=False)
        pd.DataFrame(atipicos).to_csv(ruta / "atipicos.csv", index=False)
        pd.DataFrame(suavizado).to_csv(ruta / "suavizado.csv", index=False)
        pd.concat(series).to_csv(ruta / "series_ejemplo.csv", index=False)
        return experimentos


    def _describir(self, experimento: str, unidad: str, valores: pd.Series) -> dict:
        v = valores.to_numpy(dtype=float)
        v = v[np.isfinite(v)]
        if len(v) == 0:
            return {
                "experimento": experimento,
                "unidad_de_analisis": unidad,
                "n": 0,
                **dict.fromkeys([
                    "media", "mediana", "minimo", "maximo", "varianza",
                    "desviacion_estandar", "q1", "q3", "iqr", "p10", "p90"
                ], np.nan),
            }
        q1, q3 = np.percentile(v, [25, 75])
        return {
            "experimento": experimento,
            "unidad_de_analisis": unidad,
            "n": len(v),
            "media": np.mean(v),
            "mediana": np.median(v),
            "minimo": np.min(v),
            "maximo": np.max(v),
            "varianza": np.var(v, ddof=1) if len(v) > 1 else np.nan,
            "desviacion_estandar": np.std(v, ddof=1) if len(v) > 1 else np.nan,
            "q1": q1,
            "q3": q3,
            "iqr": q3 - q1,
            "p10": np.percentile(v, 10),
            "p90": np.percentile(v, 90),
        }

    def _marcar_atipicos(self, df: pd.DataFrame) -> pd.DataFrame:
        q1, q3 = df["rapidez"].quantile([0.25, 0.75])
        iqr = q3 - q1
        limite_inferior = q1 - 1.5 * iqr
        limite_superior = q3 + 1.5 * iqr

        df["atipico"] = (df["rapidez"] < limite_inferior) | (df["rapidez"] > limite_superior)
        df["imposible_fisicamente"] = df["rapidez"] > RAPIDEZ_MAXIMA_FISICA
        df["atipico_suavizado"] = (
            df["atipico"] & (df[f"rapidez_k{VENTANA_PRINCIPAL}"] > limite_superior)
        )
        df.attrs["limites_atipicos"] = (limite_inferior, limite_superior)
        return df

    def _resumen_atipicos(self, experimento: str, df: pd.DataFrame) -> dict:
        limite_inferior, limite_superior = df.attrs["limites_atipicos"]
        validas = df["rapidez"].notna()
        n = int(validas.sum())
        atipicos = df[df["atipico"]]
        return {
            "experimento": experimento,
            "observaciones": n,
            "limite_inferior": limite_inferior,
            "limite_superior": limite_superior,
            "atipicos": len(atipicos),
            "porcentaje_atipicos": 100 * len(atipicos) / n if n > 0 else np.nan,
            "atipicos_bajos": int((atipicos["rapidez"] < limite_inferior).sum()),
            "atipicos_altos": int((atipicos["rapidez"] > limite_superior).sum()),
            "peatones_con_atipicos": atipicos["id_peaton"].nunique(),
            "sobre_limite_fisico": int(df["imposible_fisicamente"].sum()),
            "atipicos_que_persisten_al_suavizar": int(df["atipico_suavizado"].sum()),
            "rapidez_maxima": df["rapidez"].max(),
        }
    
    def _suavizar(self, df: pd.DataFrame) -> pd.DataFrame:
        grupos = df.groupby("id_peaton")["rapidez"]
        for k in VENTANAS:
            df[f"rapidez_k{k}"] = grupos.transform(lambda s: s.rolling(k, min_periods=k).mean())
        return df

    def _resumen_suavizado(self, experimento: str, df: pd.DataFrame) -> dict:
        fila = {"experimento": experimento, "desviacion_original": df["rapidez"].std()}
        for k in VENTANAS:
            columna = f"rapidez_k{k}"
            fila[f"desviacion_k{k}"] = df[columna].std()
            fila[f"perdidas_k{k}"] = int(df[columna].isna().sum() - df["rapidez"].isna().sum())
        return fila

    def _serie_ejemplo(self, experimento: str, df: pd.DataFrame) -> pd.DataFrame:
        largos = df.groupby("id_peaton").size()
        id_peaton = largos.index[np.argmin(np.abs(largos - largos.median()))]
        columnas = ["id_peaton", "tiempo_rapidez", "rapidez"] + [f"rapidez_k{k}" for k in VENTANAS]
        serie = df.loc[df["id_peaton"] == id_peaton, columnas].copy()
        serie.insert(0, "experimento", experimento)
        return serie
