from datetime import UTC, datetime, timedelta

import noticias
from modelos import Fuente, Noticia

AHORA = datetime(2026, 12, 21, 5, 0, tzinfo=UTC)
FUENTE = Fuente("mexico", "INEGI", "INEGI", "oficial", "https://ejemplo.test/rss")


def rss(items: str) -> bytes:
    return f'<rss version="2.0"><channel><title>x</title>{items}</channel></rss>'.encode()


def item(
    titulo="Sube el PIB", enlace="https://ejemplo.test/1", fecha="Sun, 20 Dec 2026 10:00:00 GMT"
):
    return (
        f"<item><title>{titulo}</title><link>{enlace}</link>"
        f"<description>&lt;p&gt;Detalle &amp;amp; más&lt;/p&gt;</description>"
        f"<pubDate>{fecha}</pubDate></item>"
    )


def noticia(enlace="https://a.test/1", dias=1, tipo="medio", grupo="A") -> Noticia:
    fecha = (AHORA - timedelta(days=dias)).isoformat()
    return Noticia("mexico", grupo, grupo, tipo, "Título", "Resumen", enlace, fecha)


def test_lee_una_noticia_y_quita_las_etiquetas_html():
    [leida] = noticias.leer_feed(FUENTE, rss(item()))
    assert (leida.titulo, leida.resumen) == ("Sube el PIB", "Detalle & más")
    assert leida.fecha == "2026-12-20T10:00:00+00:00"


def test_descarta_noticias_sin_fecha_o_sin_enlace_https():
    malas = item(fecha="") + item(enlace="") + item(enlace="javascript:alert(1)")
    assert noticias.leer_feed(FUENTE, rss(malas)) == []


def test_un_feed_roto_devuelve_lista_vacia():
    assert noticias.leer_feed(FUENTE, b"<html>error") == []


def test_recorta_resumenes_largos():
    largo = item().replace("Detalle", "palabra " * 200)
    [leida] = noticias.leer_feed(FUENTE, rss(largo))
    assert len(leida.resumen) <= noticias.MAX_RESUMEN


def test_lee_la_fecha_del_consejo_de_la_ue_en_a10_updated():
    xml = (
        b'<rss xmlns:a10="http://www.w3.org/2005/Atom" version="2.0"><channel><item>'
        b"<title>Acuerdo</title><link>https://ejemplo.test/2</link>"
        b"<a10:updated>2026-12-18T16:35:00+01:00</a10:updated></item></channel></rss>"
    )
    [leida] = noticias.leer_feed(FUENTE, xml)
    assert leida.fecha == "2026-12-18T15:35:00+00:00"


def test_unir_no_repite_enlaces_y_borra_lo_antiguo():
    unidas = noticias.unir([noticia(), noticia("https://a.test/viejo", dias=9)], [noticia()], AHORA)
    assert [n.enlace for n in unidas] == ["https://a.test/1"]


def test_unir_descarta_fechas_futuras():
    assert noticias.unir([], [noticia(dias=-3)], AHORA) == []


def test_unir_conserva_lo_que_tiene_justo_siete_dias():
    assert len(noticias.unir([], [noticia(dias=7)], AHORA)) == 1


def test_guardar_y_cargar_devuelve_lo_mismo(tmp_path):
    ruta = tmp_path / "n.json"
    noticias.guardar([noticia()], ruta)
    assert noticias.cargar(ruta) == [noticia()]
    assert noticias.cargar(tmp_path / "no_existe.json") == []


def test_todas_las_fuentes_configuradas_son_validas():
    fuentes = noticias.cargar_fuentes()
    assert {f.bloque for f in fuentes} == {"mundo", "mexico", "espana"}
    assert all(f.url.startswith("https://") and f.tipo in ("oficial", "medio") for f in fuentes)
