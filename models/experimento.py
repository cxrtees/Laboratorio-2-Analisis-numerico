"""Entidad que agrupa los datos y resultados de un experimento."""

from dataclasses import dataclass, field

import pandas as pd
from .observacion import Observacion
from .trayectoria import Trayectoria


@dataclass
class Experimento:
    """Un archivo de datos: sus observaciones, trayectorias y resultados."""

    nombre: str
    fps: float | None = None
    lineas_descartadas: int = 0

    observaciones: pd.DataFrame = field(
        default_factory=pd.DataFrame
    )

    trayectorias: list[Trayectoria] = field(default_factory=list)

    resultados_individuales: dict[int, dict[str, float]] = field(
        default_factory=dict
    )

    resultados_colectivos: dict[str, float] = field(
        default_factory=dict
    )