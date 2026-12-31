from datetime import datetime, timedelta, timezone
from pathlib import PureWindowsPath

import pytest

from headroom.calculos import (MINIMO_GUARDADO, Carpeta, agrupar, dias_para_llenarse, elegir, fecha_para_comparar,
                               la_que_mas_crece)
from headroom.config import Grupo

GB = 1024**3
AHORA = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
DIA = timedelta(days=1)

DISCO = {
    r"C:\Windows": 30, r"C:\Program Files": 20, r"C:\$Recycle.Bin": 3,
    r"C:\Users": 200,
    r"C:\Users\ana": 150, r"C:\Users\ana\Downloads": 40, r"C:\Users\ana\Documents": 100,
    r"C:\Users\ana\Documents\Pelis": 60, r"C:\Users\ana\Documents\Trabajo": 30, r"C:\Users\ana\Documents\Trabajo\Viejo": 10,
    r"C:\Users\luis": 50, r"C:\Users\luis\DOWNLOADS": 5, r"C:\Users\luis\Proyectos": 25,
}


def grupo(nombre, *rutas):
    return Grupo(nombre, tuple(PureWindowsPath(ruta) for ruta in rutas))


def tamanos(carpetas, grupos=()):
    return {carpeta.nombre: carpeta.asignado for carpeta in agrupar(carpetas, grupos).values()}


# --- Qué compite ---

def test_compite_lo_que_hay_dentro_de_los_contenedores():
    assert tamanos(DISCO) == {
        "Windows": 30, "Programas": 20, "Papelera": 3,
        "Descargas": 45,  # Los dos perfiles
        "Pelis": 60, "Trabajo": 30, "Proyectos": 25,
    }


def test_un_grupo_suma_sus_carpetas_y_estas_dejan_de_competir():
    resultado = tamanos(DISCO, [grupo("Proyectos", r"C:\Users\ana\documents\TRABAJO", r"C:\Users\luis\Proyectos")])
    assert resultado["Proyectos"] == 55
    assert "Trabajo" not in resultado


def test_lo_que_esta_dentro_de_otro_grupo_cuenta_solo_en_el_mas_especifico():
    resultado = tamanos(DISCO, [grupo("Trabajo", r"C:\Users\ana\Documents\Trabajo"),
                                grupo("Archivo", r"C:\Users\ana\Documents\Trabajo\Viejo")])
    assert (resultado["Trabajo"], resultado["Archivo"]) == (20, 10)


def test_un_grupo_dentro_de_una_carpeta_que_compite_se_le_resta():
    resultado = tamanos({**DISCO, r"C:\Users\ana\Downloads\Series": 15}, [grupo("Series", r"C:\Users\ana\Downloads\Series")])
    assert (resultado["Descargas"], resultado["Series"]) == (30, 15)


def test_rutas_anidadas_en_un_mismo_grupo_no_se_suman_dos_veces():
    assert tamanos(DISCO, [grupo("T", r"C:\Users\ana\Documents\Trabajo", r"C:\Users\ana\Documents\Trabajo\Viejo")])["T"] == 30


def test_cada_carpeta_recuerda_las_rutas_que_suma():
    descargas = next(c for c in agrupar(DISCO, ()).values() if c.nombre == "Descargas")
    assert descargas.rutas == ((r"C:\Users\ana\Downloads", 40), (r"C:\Users\luis\DOWNLOADS", 5))
    assert elegir({("carpeta",): descargas}, {})[0].rutas == descargas.rutas


def test_un_grupo_puede_ser_un_perfil_entero():
    resultado = tamanos(DISCO, [grupo("Ana", r"C:\Users\ana")])
    assert resultado["Ana"] == 150
    assert resultado["Descargas"] == 5
    assert "Pelis" not in resultado


# --- Cuáles se muestran ---

def compiten(**gb):
    return {("carpeta", nombre): Carpeta(nombre, valor * GB) for nombre, valor in gb.items()}


def nombres(carpetas):
    return [carpeta.nombre for carpeta in carpetas]


def test_se_muestran_las_cinco_mayores():
    assert nombres(elegir(compiten(a=1, b=6, c=3, d=4, e=5, f=2), None)) == ["b", "e", "d", "c", "f"]


def test_si_una_se_vacia_otra_ocupa_su_lugar():
    antes = compiten(pelis=92, a=50, b=40, c=30, d=20, e=10)
    ahora = compiten(a=50, b=40, c=30, d=20, e=10)

    elegidas = elegir(ahora, antes)
    assert nombres(elegidas) == ["a", "b", "c", "d", "e"]
    assert elegidas[-1].cambio == 0


def test_la_que_mas_crece_ocupa_el_quinto_lugar():
    antes = compiten(a=50, b=40, c=30, d=20, e=10)
    ahora = compiten(a=51, b=40, c=30, d=20, e=10, nueva=5)

    elegidas = elegir(ahora, antes)
    assert nombres(elegidas) == ["a", "b", "c", "d", "nueva"]
    assert la_que_mas_crece(elegidas).cambio == 5 * GB


def test_sin_crecimiento_apreciable_no_se_destaca_ninguna():
    assert la_que_mas_crece([Carpeta("a", GB, MINIMO_GUARDADO - 1), Carpeta("b", GB, -GB), Carpeta("c", GB, None)]) is None


# --- Con qué se compara ---

@pytest.mark.parametrize("dias, esperado", [
    ([0], None), ([4, 0], None), ([11, 0], None), ([5, 0], 5), ([10, 0], 10), ([10, 8, 5, 1, 0], 8), ([30, 7, 6, 0], 7),
])
def test_se_compara_con_el_escaneo_mas_cercano_a_una_semana(dias, esperado):
    resultado = fecha_para_comparar([AHORA - dia * DIA for dia in dias])
    assert resultado == (None if esperado is None else AHORA - esperado * DIA)


def test_sin_escaneos_no_hay_comparacion():
    assert fecha_para_comparar([]) is None


# --- Cuándo se llena ---

def lecturas(*libres):
    return [(AHORA + dia * DIA, libre) for dia, libre in enumerate(libres)]


def test_dias_al_ritmo_actual():
    assert dias_para_llenarse(lecturas(*range(100, 86, -2)), 88) == pytest.approx(44)


def test_hacen_falta_siete_dias_distintos():
    assert dias_para_llenarse(lecturas(6, 5, 4, 3, 2, 1), 1) is None
    mismo_dia = [(AHORA + timedelta(minutes=minuto), 100 - minuto) for minuto in range(20)]
    assert dias_para_llenarse(mismo_dia, 80) is None


def test_una_limpieza_puntual_no_oculta_la_tendencia():
    # Baja 2 al día, con una limpieza de 50 a mitad
    libres = [100 - 2 * dia + (50 if dia >= 10 else 0) for dia in range(14)]
    assert dias_para_llenarse(lecturas(*libres), libres[-1]) == pytest.approx(libres[-1] / 2, rel=0.01)


@pytest.mark.parametrize("libres", [[50] * 7, range(50, 57)])
def test_si_no_baja_es_estable(libres):
    assert dias_para_llenarse(lecturas(*libres), 50) == float("inf")
