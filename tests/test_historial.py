import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from headroom.servicios.disco import Espacio
from headroom.servicios.escaner import Escaneo
from headroom.servicios.historial import Historial

AHORA = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
HORA = timedelta(hours=1)


@pytest.fixture
def archivo(tmp_path):
    return tmp_path / "historial.db"


def consultar(archivo, sql):
    db = sqlite3.connect(archivo)
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


def test_guarda_una_lectura_por_hora(archivo):
    for minutos in (0, 1, 59, 60, 61):
        Historial(archivo).guardar_lectura("C:", Espacio(100, minutos), AHORA + timedelta(minutes=minutos), HORA)

    assert consultar(archivo, "SELECT fecha, libre FROM espacio") == [
        ("2026-12-30T12:00:00Z", 0), ("2026-12-30T13:00:00Z", 60)]


def test_las_fechas_se_guardan_en_utc(archivo):
    local = AHORA.astimezone(timezone(timedelta(hours=-6)))
    Historial(archivo).guardar_lectura("C:", Espacio(100, 1), local)

    assert consultar(archivo, "SELECT fecha FROM espacio") == [("2026-12-30T12:00:00Z",)]


def test_guarda_un_escaneo_con_sus_carpetas(archivo):
    Historial(archivo).guardar_escaneo(Escaneo(AHORA, "C:", 700, {"C:\\Users": 600, "C:\\Windows": 50}))

    assert consultar(archivo, "SELECT e.fecha, e.asignado, c.ruta, c.asignado FROM escaneo e JOIN carpeta c ON c.escaneo = e.id") == [
        ("2026-12-30T12:00:00Z", 700, "C:\\Users", 600), ("2026-12-30T12:00:00Z", 700, "C:\\Windows", 50)]


def test_un_escaneo_que_falla_a_medias_no_deja_nada(archivo):
    with pytest.raises(sqlite3.Error):
        Historial(archivo).guardar_escaneo(Escaneo(AHORA, "C:", 700, {"C:\\Users": 600, "C:\\Windows": None}))

    assert consultar(archivo, "SELECT * FROM escaneo") == []
    assert consultar(archivo, "SELECT * FROM carpeta") == []


def test_lee_lo_que_guardo_de_cada_unidad(archivo):
    historial = Historial(archivo)
    assert historial.fechas_escaneos("C:") == []

    reciente = Escaneo(AHORA + HORA, "C:", 700, {"C:\\Users": 600})
    for escaneo in (reciente, Escaneo(AHORA, "C:", 1, {}), Escaneo(AHORA, "D:", 2, {"D:\\a": 2})):
        historial.guardar_escaneo(escaneo)

    assert historial.fechas_escaneos("C:") == [AHORA, AHORA + HORA]
    assert historial.leer_escaneo("C:", AHORA + HORA) == reciente


def test_lecturas_desde_una_fecha(archivo):
    historial = Historial(archivo)
    for horas in range(3):
        historial.guardar_lectura("C:", Espacio(100, horas), AHORA + horas * HORA)

    assert historial.lecturas("C:", AHORA + HORA) == [(AHORA + HORA, 1), (AHORA + 2 * HORA, 2)]


def test_no_toca_un_historial_de_una_version_mas_nueva(archivo):
    db = sqlite3.connect(archivo)
    db.execute("PRAGMA user_version = 99")
    db.close()

    with pytest.raises(sqlite3.DatabaseError, match="más nueva"):
        Historial(archivo).guardar_lectura("C:", Espacio(100, 1), AHORA)
