"""Espacio libre y total de una unidad."""
import shutil
from dataclasses import dataclass


@dataclass(frozen=True)
class Espacio:
    total: int
    libre: int


def leer_espacio(unidad: str) -> Espacio:
    uso = shutil.disk_usage(unidad + "\\")
    return Espacio(uso.total, uso.free)
