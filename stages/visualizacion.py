"""Etapa de visualización científica del Laboratorio 2."""

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from models.experimento import Experimento
from pipeline.contexto import ContextoPipeline
from pipeline.etapa import EtapaPipeline

CELDA_M = 0.5
MAX_PUNTOS = 5000
MAX_TRAYECTORIAS = 20


class VisualizacionCientifica(
    EtapaPipeline[list[Experimento], list[Experimento]]
):
    def ejecutar(self, experimentos, contexto):
        ruta = contexto.ruta_salida / "graficos"
        ruta.mkdir(parents=True, exist_ok=True)
        flujo = self._leer_csv(contexto.ruta_salida / "flujo_especifico.csv")
        estados = self._leer_csv(
            contexto.ruta_salida / "modelado" / "estado_modelos.csv"
        )

        # Usar una cuadrícula común para comparar los mapas.
        datos = [e.observaciones for e in experimentos if not e.observaciones.empty]
        if not datos:
            print("  No hay observaciones para visualizar")
            return experimentos
        bordes_x = self._bordes(datos, "x")
        bordes_y = self._bordes(datos, "y")
        distribuciones, nombres, resumen = [], [], []

        for exp in experimentos:
            df = exp.observaciones
            if df.empty:
                continue
            carpeta = ruta / exp.nombre
            carpeta.mkdir(parents=True, exist_ok=True)
            self._trayectorias(exp, carpeta)
            v = df.loc[np.isfinite(df["rapidez"]), "rapidez"].to_numpy()
            if len(v):
                self._histograma(exp, v, carpeta)
                distribuciones.append(v)
                nombres.append(exp.nombre)
            self._serie_temporal(exp, carpeta)
            self._mapa_calor(exp, carpeta, bordes_x, bordes_y)

            modelos = contexto.ruta_salida / "modelado"
            if not estados.empty:
                ajustados = estados.loc[
                    (estados["experimento"] == exp.nombre) &
                    (estados["estado"] == "ajustado"), "modelo"
                ].tolist()
            else:
                ajustados = []
            if ajustados:
                pred = self._leer_csv(modelos / f"predicciones_{exp.nombre}.csv")
                self._graficos_modelos(exp, pred, ajustados, carpeta)
            else:
                print(f"  {exp.nombre}: sin modelos ajustados para graficar")

            q = flujo.loc[flujo["experimento"] == exp.nombre].copy() if not flujo.empty else pd.DataFrame()
            self._flujo_densidad(exp, q, carpeta)
            resumen.append({
                "experimento": exp.nombre,
                "densidad": exp.resultados_colectivos.get("densidad_media", np.nan),
                "flujo_total": exp.resultados_colectivos.get("flujo_medio", np.nan),
                "flujo_especifico": q["flujo_especifico"].mean() if not q.empty else np.nan
            })
            print(f"  {exp.nombre}: gráficos guardados en {carpeta}")

        if distribuciones:
            self._boxplot(distribuciones, nombres, ruta)
        if resumen:
            self._comparacion(pd.DataFrame(resumen), ruta)
        return experimentos

    def _leer_csv(self, archivo):
        try:
            return pd.read_csv(archivo)
        except (FileNotFoundError, pd.errors.EmptyDataError):
            print(f"  No hay datos disponibles en {archivo}")
            return pd.DataFrame()

    def _guardar(self, fig, archivo):
        try:
            fig.tight_layout()
            fig.savefig(archivo, dpi=150, bbox_inches="tight")
        finally:
            plt.close(fig)

    def _bordes(self, datos, columna):
        minimo = min(df[columna].min() for df in datos)
        maximo = max(df[columna].max() for df in datos)
        inicio = np.floor(minimo / CELDA_M) * CELDA_M
        fin = max(inicio + CELDA_M, np.ceil(maximo / CELDA_M) * CELDA_M)
        return np.arange(inicio, fin + CELDA_M / 2, CELDA_M)

    def _muestra(self, df):
        return df.sample(n=MAX_PUNTOS, random_state=42) if len(df) > MAX_PUNTOS else df

    def _trayectorias(self, exp, carpeta):
        fig, ax = plt.subplots(figsize=(10, 5))
        grupos = exp.observaciones.groupby("id_peaton")
        largos = grupos.size()
        ids = largos[largos >= 2].index.to_numpy()
        if len(ids) > MAX_TRAYECTORIAS:
            ids = np.random.default_rng(42).choice(ids, MAX_TRAYECTORIAS, replace=False)
        for id_peaton in ids:
            grupo = grupos.get_group(id_peaton).sort_values("frame")
            ax.plot(grupo["x"], grupo["y"], linewidth=0.9, alpha=0.75)
        ax.set(title=f"Trayectorias espaciales - {exp.nombre} ({len(ids)} peatones)",
               xlabel="X (m)", ylabel="Y (m)")
        ax.set_aspect("equal", adjustable="box")
        ax.grid(alpha=0.25)
        self._guardar(fig, carpeta / "01_trayectorias.png")

    def _histograma(self, exp, v, carpeta):
        fig, axes = plt.subplots(1, 2, figsize=(12, 4))
        axes[0].hist(v, bins=60, edgecolor="white")
        axes[0].set_title(f"Distribución completa (n={len(v):,})")
        p99 = np.percentile(v, 99)
        central = v[v <= p99]
        axes[1].hist(central, bins=60, edgecolor="white")
        axes[1].set_title(f"Detalle hasta P99 ({len(v)-len(central):,} fuera del detalle)")
        for ax in axes:
            ax.set(xlabel="Rapidez (m/s)", ylabel="Frecuencia (observaciones)")
            ax.grid(axis="y", alpha=0.2)
        fig.suptitle(f"Distribución de rapideces - {exp.nombre}")
        self._guardar(fig, carpeta / "02_histograma.png")

    def _boxplot(self, distribuciones, nombres, ruta):
        fig, axes = plt.subplots(2, 1, figsize=(max(9, len(nombres)*1.3), 9),
                                 sharex=True)
        # Ambos paneles usan todos los datos; solo cambia la escala visible.
        superior = max(float(np.percentile(v, 99)) for v in distribuciones)
        superior = max(superior, 0.1) * 1.08
        for ax in axes:
            ax.boxplot(distribuciones, showfliers=True,
                       flierprops={"markersize": 1.5, "alpha": 0.3})
            ax.set_ylabel("Rapidez (m/s)")
            ax.grid(axis="y", alpha=0.25)
        axes[0].set_title("Distribución completa, incluidos valores extremos")
        axes[1].set_title("Detalle hasta el mayor P99 (+8 % de margen)")
        axes[1].set_ylim(0, superior)
        axes[1].set_xticks(range(1, len(nombres)+1), nombres, rotation=35, ha="right")
        axes[1].set_xlabel("Experimento")
        fig.suptitle("Distribución de rapideces por experimento")
        self._guardar(fig, ruta / "03_boxplot_experimentos.png")

    def _serie_temporal(self, exp, carpeta):
        df = exp.observaciones
        ventanas = [c for c in ["rapidez_k4", "rapidez_k16", "rapidez_k48"] if c in df]
        columna = ventanas[-1] if ventanas and df[ventanas[-1]].notna().any() else "rapidez"
        conteos = df.groupby("id_peaton")[columna].count()
        if conteos.empty or conteos.max() == 0:
            print(f"  {exp.nombre}: sin rapideces para la serie temporal")
            return
        id_peaton = conteos.idxmax()
        serie = df.loc[df["id_peaton"] == id_peaton].sort_values("frame")
        tiempo = serie["tiempo_rapidez"] - df["frame"].min() / exp.fps
        fig, ax = plt.subplots(figsize=(11, 5))
        ax.plot(tiempo, serie["rapidez"], alpha=0.45, label="Original")
        for c in ventanas:
            if serie[c].notna().any():
                ax.plot(tiempo, serie[c], label=f"Media móvil k={c.split('k')[-1]}")
        ax.set(title=f"Rapidez temporal - {exp.nombre} - peatón {id_peaton}",
               xlabel="Tiempo desde el inicio del experimento (s)", ylabel="Rapidez (m/s)")
        ax.legend()
        ax.grid(alpha=0.25)
        self._guardar(fig, carpeta / "04_serie_temporal.png")

    def _mapa_calor(self, exp, carpeta, bordes_x, bordes_y):
        df = exp.observaciones
        frecuencias, x, y = np.histogram2d(df["x"], df["y"], bins=[bordes_x, bordes_y])
        fig, ax = plt.subplots(figsize=(11, 5))
        mapa = ax.pcolormesh(x, y, frecuencias.T, shading="flat", cmap="viridis")
        fig.colorbar(mapa, ax=ax, label="Observaciones acumuladas por celda")
        ax.set(title=f"Mapa de ocupación acumulada - {exp.nombre} (celda {CELDA_M} m)",
               xlabel="X (m)", ylabel="Y (m)")
        ax.set_aspect("equal", adjustable="box")
        self._guardar(fig, carpeta / "05_mapa_calor.png")

    def _graficos_modelos(self, exp, pred, ajustados, carpeta):
        if pred.empty:
            return
        modelos = [m for m in ["lineal", "weidmann"] if m in ajustados and
                   f"prediccion_{m}" in pred and f"residuo_{m}" in pred]
        if not modelos:
            return
        fig, ax = plt.subplots(figsize=(10, 6))
        for conjunto, grupo in pred.groupby("conjunto"):
            muestra = self._muestra(grupo)
            ax.scatter(muestra["espaciamiento_10"], muestra["rapidez"], s=5,
                       alpha=0.25, label=f"{conjunto} (n mostrado={len(muestra):,})")
        for modelo in modelos:
            orden = pred.sort_values("espaciamiento_10")
            indices = np.linspace(0, len(orden)-1, min(400, len(orden)), dtype=int)
            curva = orden.iloc[indices]
            ax.plot(curva["espaciamiento_10"], curva[f"prediccion_{modelo}"],
                    linewidth=2, label=modelo.capitalize())
        ax.set(title=f"Espaciamiento y modelos ajustados - {exp.nombre}",
               xlabel="Espaciamiento medio a 10 vecinos (m)", ylabel="Rapidez (m/s)")
        ax.legend()
        ax.grid(alpha=0.25)
        self._guardar(fig, carpeta / "06_ajuste_modelos.png")

        fig, axes = plt.subplots(1, len(modelos), figsize=(6*len(modelos), 5), squeeze=False)
        for ax, modelo in zip(axes[0], modelos):
            for conjunto, grupo in pred.groupby("conjunto"):
                muestra = self._muestra(grupo)
                # Incluir también los residuos extremos de cada conjunto.
                col = f"residuo_{modelo}"
                validos = grupo[col].dropna()
                if not validos.empty:
                    muestra = pd.concat([muestra, grupo.loc[[validos.idxmin(), validos.idxmax()]]]).drop_duplicates()
                ax.scatter(muestra["espaciamiento_10"], muestra[col], s=5,
                           alpha=0.25, label=f"{conjunto} (n mostrado={len(muestra):,})")
            ax.axhline(0, linestyle="--", color="black", linewidth=1)
            ax.set(title=modelo.capitalize(), xlabel="Espaciamiento medio (m)",
                   ylabel="Residuo observado - predicho (m/s)")
            ax.legend()
            ax.grid(alpha=0.25)
        fig.suptitle(f"Residuos de los modelos - {exp.nombre}")
        self._guardar(fig, carpeta / "07_residuos.png")

    def _flujo_densidad(self, exp, q, carpeta):
        colectivos = exp.resultados_colectivos
        fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
        for ax, prefijo, etiqueta in [
            (axes[0], "densidad_segundo_", "Densidad media (peatones/m²)"),
            (axes[1], "flujo_segundo_", "Cruces por intervalo (peatones)")
        ]:
            serie = sorted((int(k[len(prefijo):]), v) for k, v in colectivos.items() if k.startswith(prefijo))
            if serie:
                segundos, valores = zip(*serie)
                ax.plot(segundos, valores)
            ax.set_ylabel(etiqueta)
        if not q.empty:
            q = q.sort_values("tiempo_s")
            axes[2].plot(q["tiempo_s"], q["flujo_especifico"], linewidth=0.7)
        else:
            axes[2].text(0.5, 0.5, "Sin datos", transform=axes[2].transAxes, ha="center")
        axes[2].set(ylabel="Flujo específico (peatones/(m·s))", xlabel="Tiempo (s)")
        for ax in axes:
            ax.grid(alpha=0.25)
        fig.suptitle(f"Evolución de densidad y flujo - {exp.nombre}")
        self._guardar(fig, carpeta / "08_flujo_densidad.png")

    def _comparacion(self, resumen, ruta):
        fig, axes = plt.subplots(3, 1, figsize=(max(8, len(resumen)*1.5), 9), sharex=True)
        for ax, columna, unidad in zip(axes,
            ["densidad", "flujo_total", "flujo_especifico"],
            ["Peatones/m²", "Peatones/s", "Peatones/(m·s)"]):
            ax.bar(resumen["experimento"], resumen[columna])
            ax.set_ylabel(unidad)
            ax.set_title(columna.replace("_", " ").capitalize())
            ax.grid(axis="y", alpha=0.25)
        axes[-1].tick_params(axis="x", labelrotation=35)
        fig.suptitle("Comparación de densidad y flujos medios por experimento")
        self._guardar(fig, ruta / "08_comparacion_experimentos.png")
