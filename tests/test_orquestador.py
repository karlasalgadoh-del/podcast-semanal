from datetime import UTC, datetime

import pytest

import orquestador
from modelos import Carta, Enlace, Episodio, Noticia, Tema


def episodio(fecha: str, carta: int) -> Episodio:
    return Episodio(fecha, "T", carta, f"{fecha}.mp3", 1, 1, [])


def test_la_fecha_es_la_de_espana_y_no_la_de_londres():
    assert orquestador.fecha_madrid(datetime(2026, 7, 5, 22, 30, tzinfo=UTC)) == "2026-07-06"


def test_repetir_el_mismo_dia_no_gasta_otra_carta():
    hechos = [episodio("2026-12-22", 2024), episodio("2026-12-28", 2023)]
    assert orquestador.cartas_usadas(hechos, "2026-12-28") == {2024}


def test_el_segundo_reloj_no_repite_un_episodio_ya_hecho():
    hechos = [episodio("2026-12-28", 2024)]
    assert orquestador.hay_que_crear(hechos, "2026-12-28", "schedule") is False
    assert orquestador.hay_que_crear(hechos, "2027-01-04", "schedule") is True
    assert orquestador.hay_que_crear(hechos, "2026-12-28", "workflow_dispatch") is True


def test_cita_la_carta_y_cada_noticia_una_sola_vez():
    n = Noticia("mundo", "ONU", "ONU", "oficial", "Paz", "R", "https://onu.test/1", "2026-12-20")
    enlaces = orquestador.fuentes_citadas(Carta(2024, "https://b.test", "x"), [Tema("T", [n, n])])
    assert enlaces[1:] == [Enlace("ONU: Paz", "https://onu.test/1")]
    assert enlaces[0].url == "https://b.test"


def test_el_guion_lleva_los_cuatro_bloques_en_orden_y_el_aviso():
    bloques = {"buffett": "AAA", "mundo": "BBB", "mexico": "CCC", "espana": "DDD"}
    guion = orquestador.montar_guion(bloques)
    posiciones = [guion.index(t) for t in ("AAA", "BBB", "CCC", "DDD")]
    assert posiciones == sorted(posiciones)
    assert "inteligencia artificial" in guion


@pytest.mark.parametrize(
    ("momento_utc", "esperada"),
    [
        (datetime(2027, 1, 3, 19, 17, tzinfo=UTC), "2027-01-04"),  # domingo por la tarde
        (datetime(2027, 1, 3, 23, 30, tzinfo=UTC), "2027-01-04"),  # lunes de madrugada en España
        (datetime(2027, 1, 4, 12, 0, tzinfo=UTC), "2027-01-04"),  # lunes con mucho retraso
        (datetime(2027, 1, 5, 9, 0, tzinfo=UTC), "2027-01-04"),  # martes: no crea otro distinto
    ],
)
def test_el_reloj_siempre_prepara_el_episodio_del_lunes(momento_utc, esperada):
    assert orquestador.fecha_episodio(momento_utc, "schedule") == esperada


def test_un_episodio_a_mano_lleva_la_fecha_de_hoy():
    domingo = datetime(2027, 1, 3, 19, 0, tzinfo=UTC)
    assert orquestador.fecha_episodio(domingo, "workflow_dispatch") == "2027-01-03"
