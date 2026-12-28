"""Crea el feed (la lista de episodios que lee Pocket Casts) y la página web."""

import json
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import asdict
from datetime import datetime
from email.utils import format_datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from modelos import Enlace, Episodio

RAIZ = Path(__file__).resolve().parent
WEB = "https://karlasalgadoh-del.github.io/podcast-semanal/"
PUBLICO = RAIZ / "publico"
AUDIOS = PUBLICO / "episodios"
ARCHIVO = RAIZ / "datos" / "episodios.json"
TITULO = "Podcast semanal"
AVISO = (
    "Resumen generado con inteligencia artificial: puede contener errores. "
    "Proyecto personal y educativo, sin relación con Berkshire Hathaway. "
    "No es asesoramiento financiero."
)
DESCRIPCION = "Una carta de Warren Buffett y las noticias del mundo, México y España. " + AVISO
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ATOM = "http://www.w3.org/2005/Atom"
# El "tablón de avisos" gratuito de Google: avisa a Pocket Casts cuando hay episodio nuevo.
TABLON = "https://pubsubhubbub.appspot.com/"
MADRID = ZoneInfo("Europe/Madrid")

ET.register_namespace("itunes", ITUNES)
ET.register_namespace("atom", ATOM)


def cargar(ruta: Path = ARCHIVO) -> list[Episodio]:
    if not ruta.exists():
        return []
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return [Episodio(**{**d, "fuentes": [Enlace(**f) for f in d["fuentes"]]}) for d in datos]


def guardar(episodios: list[Episodio], ruta: Path = ARCHIVO) -> None:
    texto = json.dumps([asdict(e) for e in episodios], ensure_ascii=False, indent=1)
    ruta.write_text(texto + "\n", encoding="utf-8")


def anadir(episodios: Iterable[Episodio], nuevo: Episodio) -> list[Episodio]:
    """Un episodio por día: si se repite el día, el nuevo sustituye al anterior."""
    return [*(e for e in episodios if e.fecha != nuevo.fecha), nuevo]


def _recientes_primero(episodios: Iterable[Episodio]) -> list[Episodio]:
    return sorted(episodios, key=lambda e: e.fecha, reverse=True)


def _notas(episodio: Episodio) -> str:
    fuentes = "".join(
        f'<li><a href="{escape(f.url)}">{escape(f.nombre)}</a></li>' for f in episodio.fuentes
    )
    return f"<p>{escape(AVISO)}</p><p>Fuentes:</p><ul>{fuentes}</ul>"


def _etiqueta(padre: ET.Element, nombre: str, texto: str = "", **atributos: str) -> None:
    ET.SubElement(padre, nombre, atributos).text = texto


def _publicado(episodio: Episodio) -> str:
    """La hora real. Los primeros episodios no la guardaron: se usan las 6:00 de ese día."""
    if episodio.publicado:
        return format_datetime(datetime.fromisoformat(episodio.publicado))
    return format_datetime(datetime.fromisoformat(episodio.fecha).replace(hour=6, tzinfo=MADRID))


def _poner_item(canal: ET.Element, episodio: Episodio) -> None:
    item = ET.SubElement(canal, "item")
    url = f"{WEB}episodios/{episodio.archivo}"
    _etiqueta(item, "title", episodio.titulo)
    _etiqueta(item, "description", _notas(episodio))
    _etiqueta(item, "enclosure", url=url, length=str(episodio.bytes), type="audio/mpeg")
    _etiqueta(item, "guid", f"podcast-semanal-{episodio.fecha}", isPermaLink="false")
    _etiqueta(item, "pubDate", _publicado(episodio))
    _etiqueta(item, f"{{{ITUNES}}}duration", str(episodio.segundos))


def _poner_cabecera(canal: ET.Element) -> None:
    _etiqueta(canal, "title", TITULO)
    _etiqueta(canal, "link", WEB)
    _etiqueta(canal, f"{{{ATOM}}}link", rel="self", href=WEB + "feed.xml")
    _etiqueta(canal, f"{{{ATOM}}}link", rel="hub", href=TABLON)
    _etiqueta(canal, "description", DESCRIPCION)
    _etiqueta(canal, "language", "es-mx")
    _etiqueta(canal, f"{{{ITUNES}}}author", TITULO)
    _etiqueta(canal, f"{{{ITUNES}}}image", href=WEB + "portada.png")
    _etiqueta(canal, f"{{{ITUNES}}}explicit", "false")
    _etiqueta(canal, f"{{{ITUNES}}}block", "Yes")  # pide no salir en los directorios
    _etiqueta(canal, f"{{{ITUNES}}}category", text="Education")


def crear_rss(episodios: Iterable[Episodio]) -> bytes:
    rss = ET.Element("rss", version="2.0")
    canal = ET.SubElement(rss, "channel")
    _poner_cabecera(canal)
    for episodio in _recientes_primero(episodios):
        _poner_item(canal, episodio)
    return ET.tostring(rss, encoding="utf-8", xml_declaration=True)


def _tarjeta(e: Episodio) -> str:
    audio = f'<audio controls preload="none" src="episodios/{escape(e.archivo)}"></audio>'
    return f"<article><h2>{escape(e.titulo)}</h2>{audio}{_notas(e)}</article>"


def crear_pagina(episodios: Iterable[Episodio]) -> str:
    plantilla = (RAIZ / "plantilla.html").read_text(encoding="utf-8")
    tarjetas = "".join(_tarjeta(e) for e in _recientes_primero(episodios))
    return plantilla.replace("{{feed}}", WEB + "feed.xml").replace("{{episodios}}", tarjetas)


def publicar(episodios: list[Episodio]) -> None:
    guardar(episodios)
    (PUBLICO / "feed.xml").write_bytes(crear_rss(episodios))
    (PUBLICO / "index.html").write_text(crear_pagina(episodios), encoding="utf-8")
