"""Historial en SQLite: lecturas de espacio libre y escaneos."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from headroom.servicios.disco import Espacio
from headroom.servicios.escaner import Escaneo

VERSION = 1
ESQUEMA = """
CREATE TABLE espacio (
    unidad TEXT NOT NULL,
    fecha TEXT NOT NULL,
    libre INTEGER NOT NULL,
    total INTEGER NOT NULL,
    PRIMARY KEY (unidad, fecha)
) WITHOUT ROWID;
CREATE TABLE escaneo (
    id INTEGER PRIMARY KEY,
    unidad TEXT NOT NULL,
    fecha TEXT NOT NULL,
    asignado INTEGER NOT NULL,
    UNIQUE (unidad, fecha)
);
CREATE TABLE carpeta (
    escaneo INTEGER NOT NULL REFERENCES escaneo (id) ON DELETE CASCADE,
    ruta TEXT NOT NULL,
    asignado INTEGER NOT NULL,
    PRIMARY KEY (escaneo, ruta)
) WITHOUT ROWID;
"""


class Historial:
    """Abre una conexión por operación: la página llama desde hilos distintos."""

    def __init__(self, archivo: Path):
        self._archivo = archivo

    def guardar_lectura(self, unidad: str, espacio: Espacio, fecha: datetime, cada: timedelta = timedelta(0)):
        """No guarda nada si ya hay una lectura más reciente que `cada`."""
        with self._conectar() as db:
            db.execute(
                """INSERT OR REPLACE INTO espacio (unidad, fecha, libre, total)
                   SELECT ?, ?, ?, ?
                   WHERE NOT EXISTS (SELECT 1 FROM espacio WHERE unidad = ? AND fecha > ? AND fecha <= ?)""",
                (unidad, _texto(fecha), espacio.libre, espacio.total, unidad, _texto(fecha - cada), _texto(fecha)),
            )

    def guardar_escaneo(self, escaneo: Escaneo):
        with self._conectar() as db:
            cursor = db.execute("INSERT INTO escaneo (unidad, fecha, asignado) VALUES (?, ?, ?)",
                                (escaneo.unidad, _texto(escaneo.fecha), escaneo.asignado))
            db.executemany("INSERT INTO carpeta (escaneo, ruta, asignado) VALUES (?, ?, ?)",
                           [(cursor.lastrowid, ruta, asignado) for ruta, asignado in escaneo.carpetas.items()])

    def fechas_escaneos(self, unidad: str) -> list[datetime]:
        """De la más antigua a la más reciente."""
        with self._conectar("DEFERRED") as db:
            filas = db.execute("SELECT fecha FROM escaneo WHERE unidad = ? ORDER BY fecha", (unidad,)).fetchall()
        return [_fecha(fecha) for fecha, in filas]

    def leer_escaneo(self, unidad: str, fecha: datetime) -> Escaneo:
        with self._conectar("DEFERRED") as db:
            numero, asignado = db.execute("SELECT id, asignado FROM escaneo WHERE unidad = ? AND fecha = ?",
                                          (unidad, _texto(fecha))).fetchone()
            carpetas = dict(db.execute("SELECT ruta, asignado FROM carpeta WHERE escaneo = ?", (numero,)))
        return Escaneo(fecha, unidad, asignado, carpetas)

    def lecturas(self, unidad: str, desde: datetime) -> list[tuple[datetime, int]]:
        """Fecha y bytes libres de cada lectura."""
        with self._conectar("DEFERRED") as db:
            filas = db.execute("SELECT fecha, libre FROM espacio WHERE unidad = ? AND fecha >= ? ORDER BY fecha",
                               (unidad, _texto(desde))).fetchall()
        return [(_fecha(fecha), libre) for fecha, libre in filas]

    @contextmanager
    def _conectar(self, tipo="IMMEDIATE"):
        """Una transacción: se guarda todo o, si algo falla, nada."""
        db = sqlite3.connect(self._archivo, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            self._preparar(db)
            db.execute(f"BEGIN {tipo}")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")
        finally:
            db.close()

    @staticmethod
    def _preparar(db):
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == VERSION:
            return
        if version > VERSION:
            raise sqlite3.DatabaseError(f"El historial es de una versión más nueva ({version})")

        db.execute("PRAGMA journal_mode = WAL")
        db.execute("BEGIN IMMEDIATE")
        try:
            # El otro proceso pudo crearlo mientras se esperaba
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                for orden in filter(str.strip, ESQUEMA.split(";")):
                    db.execute(orden)
                db.execute(f"PRAGMA user_version = {VERSION}")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        db.execute("COMMIT")


def _texto(fecha: datetime) -> str:
    # En UTC y con el mismo formato siempre, el orden alfabético es el cronológico
    return fecha.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fecha(texto: str) -> datetime:
    return datetime.fromisoformat(texto)
