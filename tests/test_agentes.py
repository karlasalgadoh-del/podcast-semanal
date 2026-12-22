import pytest

from agentes import buffett, guionista, investigador, verificador
from modelos import Noticia, Tema


def noticia(grupo: str, tipo: str = "medio") -> Noticia:
    enlace = f"https://{grupo}.test/{tipo}"
    return Noticia("mundo", grupo, grupo, tipo, "T", "R", enlace, "2026-12-20T10:00:00+00:00")


class GeminiFalso:
    """Sustituye a Gemini: devuelve respuestas preparadas y apunta lo que se le pide."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.peticiones = []

    def preguntar(self, instrucciones, tarea, esquema):
        self.peticiones.append(tarea)
        return self.respuestas.pop(0)


# Lo oficial va primero, igual que en la lista numerada que ve Gemini.
NOTICIAS = [noticia("ONU", "oficial"), noticia("A"), noticia("B"), noticia("A")]


@pytest.mark.parametrize(
    ("ids", "vale"),
    [([1], False), ([1, 2], True), ([1, 3], False), ([0], True), ([], False), ([1, 99], False)],
)
def test_un_tema_necesita_fuente_oficial_o_dos_medios_distintos(ids, vale):
    gemini = GeminiFalso({"temas": [{"titulo": "Tema", "noticias": ids}]})
    assert bool(investigador.investigar(gemini, "mundo", NOTICIAS)) is vale


def test_sin_noticias_no_se_pregunta_a_gemini():
    gemini = GeminiFalso()
    assert investigador.investigar(gemini, "mundo", []) == []
    assert gemini.peticiones == []


def palabras(n: int) -> str:
    return "palabra " * n


TEMA = [Tema("Tema", [noticia("A"), noticia("B")])]


def test_el_guionista_acepta_un_texto_con_la_longitud_pedida():
    gemini = GeminiFalso({"texto": palabras(800)})
    assert guionista.contar(guionista.escribir_noticias(gemini, "mundo", TEMA)) == 800
    assert len(gemini.peticiones) == 1


def test_el_guionista_pide_corregir_un_texto_demasiado_corto():
    gemini = GeminiFalso({"texto": palabras(300)}, {"texto": palabras(820)})
    assert guionista.contar(guionista.escribir_noticias(gemini, "mundo", TEMA)) == 820
    assert "300" in gemini.peticiones[1]


def test_el_guionista_se_queda_con_el_intento_mas_cercano():
    gemini = GeminiFalso({"texto": palabras(600)}, {"texto": palabras(200)})
    assert guionista.contar(guionista.escribir_noticias(gemini, "mundo", TEMA)) == 600


def test_sin_temas_confirmados_el_bloque_lo_dice_y_no_inventa():
    gemini = GeminiFalso()
    texto = guionista.escribir_noticias(gemini, "espana", [])
    assert "España" in texto and "confirmad" in texto
    assert gemini.peticiones == []


def test_el_verificador_devuelve_el_texto_corregido():
    gemini = GeminiFalso({"problemas": ["cifra sin fuente"], "texto": palabras(95)})
    assert verificador.revisar(gemini, palabras(100), "material").strip() == palabras(95).strip()


def test_el_verificador_falla_si_la_correccion_vacia_el_texto():
    gemini = GeminiFalso({"problemas": [], "texto": "nada"})
    with pytest.raises(verificador.RevisionInvalida):
        verificador.revisar(gemini, palabras(100), "material")


INDICE = '<a href="1977.html">1</a><a href="2003.html">2</a><a href="2023ltr.pdf">3</a><a HREF="2024ltr.pdf">4</a><a href="filelist.xml">5</a>'


def test_lee_las_cartas_del_indice():
    cartas = buffett.leer_indice(INDICE)
    assert sorted(cartas) == [1977, 2003, 2023, 2024]
    assert cartas[2024] == "https://www.berkshirehathaway.com/letters/2024ltr.pdf"


def test_elige_la_carta_mas_reciente_que_no_se_ha_usado():
    cartas = buffett.leer_indice(INDICE)
    assert buffett.elegir_ano(cartas, usadas=set()) == 2024
    assert buffett.elegir_ano(cartas, usadas={2024, 2023}) == 2003


def test_cuando_se_acaban_las_cartas_lo_dice():
    with pytest.raises(buffett.SinCartas):
        buffett.elegir_ano({2024: "x"}, usadas={2024})


def test_encuentra_el_pdf_en_las_paginas_intermedias():
    pagina = '<a HREF="http://www.adobe.com/x.html">Adobe</a><a HREF="final1999pdf.pdf">PDF</a>'
    url = "https://www.berkshirehathaway.com/letters/1999.html"
    esperado = "https://www.berkshirehathaway.com/letters/final1999pdf.pdf"
    assert buffett.enlace_pdf(pagina, url) == esperado
    assert buffett.enlace_pdf("<p>carta completa</p>", url) is None


def con_titulo(titulo: str, grupo: str, tipo: str = "medio") -> Noticia:
    enlace = f"https://{grupo}.test/{len(titulo)}"
    return Noticia("mexico", grupo, grupo, tipo, titulo, "", enlace, "2026-12-20T10:00:00+00:00")


def test_la_preseleccion_prefiere_lo_oficial_y_lo_que_cuentan_varios_medios():
    sola = con_titulo("Receta tradicional para preparar romeritos navideños", "A")
    una = con_titulo("Banxico recorta tasa interés diciembre", "A")
    otra = con_titulo("Recorta Banxico la tasa de interés", "B")
    oficial = con_titulo("Índice nacional de precios", "INEGI", "oficial")
    assert investigador.preseleccionar([sola, una, otra, oficial], 3) == [oficial, una, otra]


def test_la_preseleccion_no_cuenta_dos_veces_al_mismo_grupo():
    una = con_titulo("Banxico recorta tasa interés diciembre", "A")
    repetida = con_titulo("Banxico recorta tasa interés", "A")
    assert investigador.contar_apoyos([una, repetida]) == [0, 0]
