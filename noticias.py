"""Recoge titulares de las fuentes permitidas y guarda los de los últimos 7 días.

Se ejecuta a diario porque muchas fuentes solo muestran las noticias de las últimas horas.
"""

import html
import json
import re
import tomllib
from calendar import timegm
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import feedparser
import requests

from modelos import Fuente, Noticia

RAIZ = Path(__file__).resolve().parent
ARCHIVO = RAIZ / "datos" / "noticias.json"
MAX_RESUMEN = 300
DIAS = timedelta(days=7)
MARGEN_RELOJ = timedelta(hours=2)
NAVEGADOR = {"User-Agent": "podcast-semanal/1.0"}


def cargar_fuentes() -> list[Fuente]:
    datos = tomllib.loads((RAIZ / "fuentes.toml").read_text(encoding="utf-8"))
    return [Fuente(**fuente) for fuente in datos["fuente"]]


def _texto_limpio(texto: str) -> str:
    sin_etiquetas = re.sub(r"<[^>]+>", " ", html.unescape(texto))
    return " ".join(html.unescape(sin_etiquetas).split())


def _fecha(entrada: feedparser.FeedParserDict) -> str:
    momento = entrada.get("published_parsed") or entrada.get("updated_parsed")
    if not momento:
        return ""
    return datetime.fromtimestamp(timegm(momento), UTC).isoformat()


def _a_noticia(fuente: Fuente, entrada: feedparser.FeedParserDict) -> Noticia:
    return Noticia(
        bloque=fuente.bloque,
        fuente=fuente.nombre,
        grupo=fuente.grupo,
        tipo=fuente.tipo,
        titulo=_texto_limpio(entrada.get("title", ""))[:MAX_RESUMEN],
        resumen=_texto_limpio(entrada.get("summary", ""))[:MAX_RESUMEN],
        enlace=entrada.get("link", ""),
        fecha=_fecha(entrada),
    )


def _es_valida(noticia: Noticia) -> bool:
    return bool(noticia.titulo and noticia.fecha) and noticia.enlace.startswith("https://")


def leer_feed(fuente: Fuente, contenido: bytes) -> list[Noticia]:
    entradas = feedparser.parse(contenido).entries
    return [n for n in (_a_noticia(fuente, e) for e in entradas) if _es_valida(n)]


def _descargar(fuente: Fuente) -> list[Noticia]:
    """Si una fuente falla se anota y se sigue con las demás."""
    try:
        respuesta = requests.get(fuente.url, headers=NAVEGADOR, timeout=30)
        respuesta.raise_for_status()
    except requests.RequestException as error:
        print(f"AVISO fuente={fuente.nombre!r} error={type(error).__name__}")
        return []
    leidas = leer_feed(fuente, respuesta.content)
    print(f"INFO fuente={fuente.nombre!r} noticias={len(leidas)}")
    return leidas


def unir(viejas: Iterable[Noticia], nuevas: Iterable[Noticia], ahora: datetime) -> list[Noticia]:
    """Junta lo guardado y lo nuevo, sin repetir enlaces y sin pasar de 7 días."""
    por_enlace = {(n.bloque, n.enlace): n for n in [*viejas, *nuevas]}
    desde, hasta = ahora - DIAS, ahora + MARGEN_RELOJ
    recientes = [
        n for n in por_enlace.values() if desde <= datetime.fromisoformat(n.fecha) <= hasta
    ]
    return sorted(recientes, key=lambda n: (n.bloque, n.fecha, n.enlace), reverse=True)


def cargar(ruta: Path = ARCHIVO) -> list[Noticia]:
    if not ruta.exists():
        return []
    return [Noticia(**n) for n in json.loads(ruta.read_text(encoding="utf-8"))]


def guardar(noticias: list[Noticia], ruta: Path = ARCHIVO) -> None:
    texto = json.dumps([asdict(n) for n in noticias], ensure_ascii=False, indent=1)
    ruta.write_text(texto + "\n", encoding="utf-8")


def recolectar() -> list[Noticia]:
    with ThreadPoolExecutor(max_workers=8) as equipo:
        listas = list(equipo.map(_descargar, cargar_fuentes()))
    juntas = unir(cargar(), [n for lista in listas for n in lista], datetime.now(UTC))
    guardar(juntas)
    print(f"INFO noticias_guardadas={len(juntas)}")
    return juntas


if __name__ == "__main__":
    recolectar()
