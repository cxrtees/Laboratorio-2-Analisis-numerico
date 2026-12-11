"""Análisis complementario: sensibilidad de los modelos a saltos extremos.

No modifica los datos ni los resultados originales del pipeline.
El umbral de 10 m/s es exploratorio, no un criterio general de limpieza.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from stages.modelado import ModeladoMatematico, modelo_lineal, modelo_weidmann


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=Path('results/final'))
    parser.add_argument('--umbral', type=float, default=10.0)
    args = parser.parse_args()
    if not np.isfinite(args.umbral) or args.umbral <= 0:
        parser.error('El umbral debe ser positivo y finito.')
    archivos = sorted((args.results / 'modelado').glob('predicciones_*.csv'))
    if not archivos:
        parser.error('No se encontraron predicciones en el directorio indicado.')
    etapa = ModeladoMatematico()
    filas, extremos, parametros = [], [], []
    for archivo in archivos:
        df = pd.read_csv(archivo)
        nombre = archivo.stem.removeprefix('predicciones_')
        df = df.loc[np.isfinite(df['rapidez']) & np.isfinite(df['espaciamiento_10'])].copy()
        ajuste = df.loc[df['conjunto'] == 'ajuste']
        evaluacion = df.loc[df['conjunto'] == 'evaluacion']
        ajuste_filtrado = ajuste.loc[ajuste['rapidez'] <= args.umbral]
        eval_filtrada = evaluacion.loc[evaluacion['rapidez'] <= args.umbral]
        extremos.append(df.loc[df['rapidez'] > args.umbral].copy())
        for modelo, funcion, nombres in [('lineal', modelo_lineal, ['a','b']), ('weidmann', modelo_weidmann, ['v0','T','ell'])]:
            columna = f'prediccion_{modelo}'
            if columna not in df or evaluacion.empty:
                continue
            def metricas(datos, pred):
                if datos.empty:
                    return {'mse': np.nan, 'rmse': np.nan, 'r2': np.nan}
                return etapa._calcular_metricas(datos['rapidez'].to_numpy(), np.asarray(pred))
            original = metricas(evaluacion, evaluacion[columna])
            original_filtrado = metricas(eval_filtrada, eval_filtrada[columna])
            errores2 = (evaluacion['rapidez'] - evaluacion[columna]) ** 2
            suma = errores2.sum()
            aporte = 100 * errores2[evaluacion['rapidez'] > args.umbral].sum() / suma if suma > 0 else np.nan
            nuevo = {'mse': np.nan, 'rmse': np.nan, 'r2': np.nan}
            estado = 'datos insuficientes'
            if len(ajuste_filtrado) >= 4 and ajuste_filtrado['espaciamiento_10'].nunique() >= 3 and not eval_filtrada.empty:
                try:
                    valores, _, _, aviso = etapa._ajustar_modelo(modelo, funcion, ajuste_filtrado['espaciamiento_10'].to_numpy(), ajuste_filtrado['rapidez'].to_numpy())
                    nuevo = metricas(eval_filtrada, funcion(eval_filtrada['espaciamiento_10'].to_numpy(), *valores))
                    estado = 'ajustado con aviso de covarianza' if aviso else 'ajustado'
                    parametros.extend({'experimento': nombre, 'modelo': modelo, 'parametro': p, 'valor': v} for p, v in zip(nombres, valores))
                except (RuntimeError, ValueError) as error:
                    estado = str(error)
            fila = {'experimento': nombre, 'modelo': modelo, 'umbral_m_s': args.umbral,
                    'n_ajuste_original': len(ajuste), 'excluidos_ajuste': len(ajuste)-len(ajuste_filtrado),
                    'n_evaluacion_original': len(evaluacion), 'excluidos_evaluacion': len(evaluacion)-len(eval_filtrada),
                    'n_evaluacion_filtrada': len(eval_filtrada), 'porcentaje_error_cuadratico_extremos': aporte,
                    'estado_reajuste': estado}
            for etiqueta, m in [('original',original), ('original_eval_filtrada',original_filtrado), ('reajustado_eval_filtrada',nuevo)]:
                fila.update({f'{k}_{etiqueta}':m[k] for k in ('mse','rmse','r2')})
            filas.append(fila)
            print(f'{nombre} {modelo}: RMSE original={original["rmse"]:.4f}, original en eval. filtrada={original_filtrado["rmse"]:.4f}, reajustado en eval. filtrada={nuevo["rmse"]:.4f}, extremos explican {aporte:.2f}% del error cuadratico')
    salida = args.results / f'diagnostico_atipicos_{args.umbral:g}'
    salida.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(filas).to_csv(salida/'sensibilidad_modelos.csv', index=False)
    pd.concat(extremos, ignore_index=True).to_csv(salida/'registros_extremos.csv', index=False)
    pd.DataFrame(parametros, columns=['experimento','modelo','parametro','valor']).to_csv(salida/'parametros_reajustados.csv', index=False)
    print(f'Resultados complementarios: {salida}')


if __name__ == '__main__':
    main()
