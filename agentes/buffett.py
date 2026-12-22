"""AGENTE BUFFETT: elige la carta de la semana y la convierte en texto."""

import html
import io
import re
from collections.abc import Container
from urllib.parse import urljoin

import requests
from pypdf import PdfReader

from modelos import Carta

INDICE = "https://www.berkshirehathaway.com/letters/letters.html"
NAVEGADOR = {"User-Agent": "podcast-semanal/1.0"}
MIN_PALABRAS = 1500


class SinCartas(RuntimeError):
    """Ya se han usado todas las cartas."""


class CartaIlegible(RuntimeError):
    """La carta se descargó, pero no se pudo leer entera."""


def leer_indice(pagina: str) -> dict[int, str]:
    """Busca en la página oficial los enlaces del tipo 1977.html o 2024ltr.pdf."""
    enlaces = re.findall(r'href="((\d{4})(?:ltr)?\.(?:html|pdf))"', pagina, re.IGNORECASE)
    return {int(ano): urljoin(INDICE, archivo) for archivo, ano in enlaces}


def elegir_ano(cartas: Container[int], usadas: set[int]) -> int:
    """La más reciente que todavía no ha salido en el podcast."""
    pendientes = set(cartas) - usadas
    if not pendientes:
        raise SinCartas("Ya se han usado todas las cartas: toca elegir otro contenido.")
    return max(pendientes)


def enlace_pdf(pagina: str, url: str) -> str | None:
    """De 1998 a 2003 el índice lleva a una página intermedia que enlaza el PDF."""
    encontrado = re.search(r'href="([^":]+\.pdf)"', pagina, re.IGNORECASE)
    if not encontrado:
        return None
    return urljoin(url, encontrado.group(1))


def _descargar(url: str) -> requests.Response:
    respuesta = requests.get(url, headers=NAVEGADOR, timeout=60)
    respuesta.raise_for_status()
    return respuesta


def _texto_pdf(url: str) -> str:
    paginas = PdfReader(io.BytesIO(_descargar(url).content)).pages
    return "\n".join(pagina.extract_text() for pagina in paginas)


def _texto_html(url: str) -> str:
    pagina = _descargar(url).content.decode("cp1252", errors="replace")
    pdf = enlace_pdf(pagina, url)
    if pdf:
        return _texto_pdf(pdf)
    return html.unescape(re.sub(r"<[^>]+>", " ", pagina))


LECTORES = {"pdf": _texto_pdf, "html": _texto_html}


def leer_carta(ano: int, url: str) -> Carta:
    texto = LECTORES[url.rsplit(".", 1)[-1].lower()](url)
    palabras = len(texto.split())
    print(f"INFO carta={ano} palabras={palabras}")
    if palabras < MIN_PALABRAS:
        raise CartaIlegible(f"La carta de {ano} solo tiene {palabras} palabras legibles.")
    return Carta(ano, url, texto)


def carta_de_la_semana(usadas: set[int]) -> Carta:
    cartas = leer_indice(_descargar(INDICE).text)
    ano = elegir_ano(cartas, usadas)
    return leer_carta(ano, cartas[ano])
