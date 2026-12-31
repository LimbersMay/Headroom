"""El resumen que publica Nexus, el organizador de archivos. Es opcional: sin Nexus, el widget no cambia."""
import json
import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

ARCHIVO = Path(os.environ["LOCALAPPDATA"]) / "Nexus" / "status.json"
VERSION = 1


class ErrorNexus(Exception):
    pass


@dataclass(frozen=True)
class PorIrse:
    nombre: str
    ruta: str
    fecha: date  # Desde ese día, la siguiente ejecución de Nexus lo elimina
    tamano: int | None
    definitivo: bool  # Sin pasar por la papelera


@dataclass(frozen=True)
class EstadoNexus:
    terminado: datetime
    movidos: int
    errores: int
    registro: str
    por_irse: tuple[PorIrse, ...]


def leer_nexus(archivo: Path = ARCHIVO) -> EstadoNexus | None:
    """El último resumen, o None si Nexus no está o todavía no se ha ejecutado."""
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise ErrorNexus(f"{archivo}: {error}") from error

    # La versión sube cuando un campo cambia de significado: adivinar podría anunciar un borrado que no es
    version = datos.get("version") if isinstance(datos, dict) else None
    if version != VERSION:
        raise ErrorNexus(f"{archivo}: versión {version!r}, y se esperaba la {VERSION}")
    try:
        return EstadoNexus(
            terminado=datetime.fromisoformat(datos["finishedAt"]),
            movidos=_entero(datos["moved"]),
            errores=_entero(datos["errors"]),
            registro=str(datos["logPath"]),
            por_irse=tuple(PorIrse(
                nombre=str(x["name"]),
                ruta=str(x["path"]),
                fecha=date.fromisoformat(x["removalDate"]),
                tamano=None if x["sizeInBytes"] is None else _entero(x["sizeInBytes"]),
                definitivo=x["action"] == "delete",
            ) for x in datos["expiring"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise ErrorNexus(f"{archivo}: {type(error).__name__} {error}") from error


def _entero(valor) -> int:
    if not isinstance(valor, int):
        raise TypeError(f"se esperaba un número y es {valor!r}")
    return valor
