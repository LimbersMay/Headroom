import logging

import pytest

from headroom import __main__ as arranque


@pytest.fixture
def app(tmp_path, monkeypatch):
    """La aplicación con su carpeta de datos temporal, sin abrir ventanas de verdad."""
    avisos, abiertos = [], []
    monkeypatch.setattr(arranque, "CARPETA_DATOS", tmp_path / "Headroom")
    monkeypatch.setattr(arranque, "avisar", avisos.append)
    monkeypatch.setattr(arranque, "abrir_widget", abiertos.append)
    yield tmp_path / "Headroom", avisos, abiertos

    logger = logging.getLogger("headroom")
    for manejador in list(logger.handlers):
        logger.removeHandler(manejador)
        manejador.close()


def test_primer_arranque_crea_la_carpeta_y_abre_el_widget(app):
    carpeta, avisos, abiertos = app

    assert arranque.main([]) == 0
    assert carpeta.is_dir()
    assert abiertos[0].unidad == "C:"
    assert not avisos


def test_una_configuracion_incorrecta_se_avisa_y_se_anota(app):
    carpeta, avisos, abiertos = app
    carpeta.mkdir()
    (carpeta / "config.json").write_text("{", encoding="utf-8")

    assert arranque.main(["widget"]) == 1
    assert not abiertos
    assert "config.json" in avisos[0]
    assert "config.json" in (carpeta / "widget.log").read_text(encoding="utf-8")


def test_un_error_inesperado_se_avisa_y_se_anota(app, monkeypatch):
    carpeta, avisos, _ = app

    def fallar(_):
        raise RuntimeError("sin motor de Edge")

    monkeypatch.setattr(arranque, "abrir_widget", fallar)

    assert arranque.main([]) == 1
    assert "widget.log" in avisos[0]
    assert "sin motor de Edge" in (carpeta / "widget.log").read_text(encoding="utf-8")
