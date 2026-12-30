"""Cuánto ocupa cada carpeta. Es el único sitio que sabe que existe WizTree."""
import csv
import subprocess
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

TAREA = "Headroom - Escaneo"  # La crea scripts/instalar-tareas.ps1
LIMITE_SEGUNDOS = 600


class ErrorEscaneo(Exception):
    pass


@dataclass(frozen=True)
class Escaneo:
    fecha: datetime
    unidad: str
    asignado: int
    carpetas: dict[str, int]  # Ruta sin barra final → bytes asignados


class Escaner(ABC):
    @abstractmethod
    def escanear(self, unidad: str) -> Escaneo:
        """Lanza ErrorEscaneo si no se obtiene un escaneo completo y nuevo."""


class EscanerWizTree(Escaner):
    def __init__(self, archivo_csv: Path, lanzar: Callable[[], None] | None = None):
        self._csv = archivo_csv
        self._lanzar = lanzar or lanzar_tarea

    def escanear(self, unidad: str) -> Escaneo:
        try:
            # Sin el anterior, el que aparezca es por fuerza el nuevo
            self._csv.unlink(missing_ok=True)
            self._lanzar()
            return leer_csv(self._csv, unidad)
        except OSError as error:
            raise ErrorEscaneo(f"No se pudo usar {self._csv}: {error}") from error
        finally:
            self._descartar()

    def _descartar(self):
        try:
            self._csv.unlink(missing_ok=True)
        except OSError:
            pass  # Se borra al empezar el siguiente


def lanzar_tarea(nombre: str = TAREA, limite: int = LIMITE_SEGUNDOS):
    """Lanza la tarea programada, que sí tiene permisos de administrador, y espera a que termine."""
    # PowerShell y no schtasks: los estados de schtasks cambian con el idioma de Windows.
    # LastRunTime evita dar por terminada una tarea que todavía no ha empezado.
    orden = f"""
        $ErrorActionPreference = 'Stop'
        $antes = (Get-ScheduledTaskInfo -TaskName '{nombre}').LastRunTime
        Start-ScheduledTask -TaskName '{nombre}'
        do {{
            Start-Sleep -Milliseconds 500
            $info = Get-ScheduledTaskInfo -TaskName '{nombre}'
            $estado = [int](Get-ScheduledTask -TaskName '{nombre}').State
        }} while ($info.LastRunTime -eq $antes -or $estado -in 2, 4)
        exit $info.LastTaskResult
    """
    try:
        proceso = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", orden],
            capture_output=True, text=True, errors="replace", timeout=limite, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired as error:
        raise ErrorEscaneo(f'La tarea "{nombre}" no terminó en {limite} segundos') from error
    if proceso.returncode != 0:
        detalle = " ".join(proceso.stderr.split())[:300]
        raise ErrorEscaneo(f'La tarea "{nombre}" falló con el código {proceso.returncode}. {detalle}'.strip())


def leer_csv(archivo: Path, unidad: str) -> Escaneo:
    if not archivo.exists():
        raise ErrorEscaneo("WizTree terminó sin crear el CSV")

    fecha = datetime.fromtimestamp(archivo.stat().st_mtime, timezone.utc)
    carpetas = {}
    columna = None
    with archivo.open(encoding="utf-8-sig", errors="replace", newline="") as texto:
        for fila in csv.reader(texto):
            if columna is None:
                # Antes de la cabecera puede haber una línea de publicidad
                if "Allocated" in fila:
                    columna = fila.index("Allocated")
                continue
            try:
                ruta, asignado = fila[0], int(fila[columna])
            except (IndexError, ValueError) as error:
                raise ErrorEscaneo(f"El CSV tiene una línea incompleta: {fila}") from error
            if ruta.endswith("\\"):
                carpetas[ruta.rstrip("\\")] = asignado

    if columna is None:
        raise ErrorEscaneo('El CSV no tiene la columna "Allocated"')
    # La unidad queda como "C:" al quitar la barra
    asignado = carpetas.pop(unidad, None)
    if asignado is None or not carpetas:
        raise ErrorEscaneo(f"El CSV no contiene la unidad {unidad}. ¿La tarea escanea otra?")
    return Escaneo(fecha, unidad, asignado, carpetas)
