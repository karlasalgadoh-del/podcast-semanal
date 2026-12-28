import xml.etree.ElementTree as ET
from dataclasses import replace

import pytest

import feed
import voz
from modelos import Enlace, Episodio

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def episodio(fecha="2026-12-28", carta=2024, titulo="Carta & mundo") -> Episodio:
    fuentes = [Enlace("ONU <b>", "https://a.test/?a=1&b=2")]
    return Episodio(fecha, titulo, carta, f"{fecha}.mp3", 6_480_000, 1080, fuentes)


def test_el_feed_es_xml_valido_con_audio_y_duracion():
    item = ET.fromstring(feed.crear_rss([episodio()])).find("channel/item")
    audio = item.find("enclosure").attrib
    assert audio["url"] == feed.WEB + "episodios/2026-12-28.mp3"
    assert (audio["length"], audio["type"]) == ("6480000", "audio/mpeg")
    assert item.find(ITUNES + "duration").text == "1080"
    assert "2026" in item.find("pubDate").text


def test_el_feed_pide_no_aparecer_en_directorios():
    canal = ET.fromstring(feed.crear_rss([])).find("channel")
    assert canal.find(ITUNES + "block").text == "Yes"


def test_el_episodio_mas_nuevo_va_primero():
    canal = ET.fromstring(feed.crear_rss([episodio("2026-12-21"), episodio("2026-12-28")]))
    assert "2026-12-28" in canal.find("channel/item/enclosure").attrib["url"]


def test_la_pagina_web_escapa_el_texto_de_las_fuentes():
    pagina = feed.crear_pagina([episodio()])
    assert "ONU &lt;b&gt;" in pagina and "ONU <b>" not in pagina


def test_repetir_un_dia_reemplaza_el_episodio():
    juntos = feed.anadir([episodio()], episodio(titulo="Nuevo"))
    assert [e.titulo for e in juntos] == ["Nuevo"]


def test_guardar_y_cargar_episodios(tmp_path):
    ruta = tmp_path / "e.json"
    feed.guardar([episodio()], ruta)
    assert feed.cargar(ruta) == [episodio()]
    assert feed.cargar(tmp_path / "nada.json") == []


def test_calcula_la_duracion_a_partir_del_tamano():
    assert voz.duracion(6_000 * 60 * 18) == 18 * 60


def test_quita_simbolos_que_la_voz_leeria_mal():
    assert voz.limpiar("## Hola **mundo** [1]\n\n* Fin") == "Hola mundo\n\nFin"


def test_la_fecha_de_publicacion_es_la_real_y_no_una_futura():
    nuevo = replace(episodio("2027-01-04"), publicado="2027-01-03T23:10:00+00:00")
    texto = ET.fromstring(feed.crear_rss([nuevo])).find("channel/item/pubDate").text
    assert texto == "Sun, 03 Jan 2027 23:10:00 +0000"


@pytest.mark.parametrize(("palabras", "ritmo"), [(3000, "+0%"), (3352, "+7%"), (9000, "+10%")])
def test_la_voz_acelera_un_poco_si_el_guion_se_pasa_de_largo(palabras, ritmo):
    assert voz.ritmo("palabra " * palabras) == ritmo


def test_el_feed_dice_donde_se_anuncian_los_episodios_nuevos():
    canal = ET.fromstring(feed.crear_rss([])).find("channel")
    enlaces = {
        e.get("rel"): e.get("href") for e in canal.findall("{http://www.w3.org/2005/Atom}link")
    }
    assert enlaces == {"self": feed.WEB + "feed.xml", "hub": "https://pubsubhubbub.appspot.com/"}
