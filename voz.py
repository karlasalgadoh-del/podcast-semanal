"""Convierte el guion en audio con una voz mexicana gratuita de Microsoft."""

import asyncio
import re
from pathlib import Path

import aiohttp
import edge_tts

VOZ = "es-MX-DaliaNeural"
BYTES_POR_SEGUNDO = 6_000  # el audio llega a 48 kilobits por segundo
INTENTOS = 4
ESPERA = 20
PALABRAS_POR_MINUTO = 161  # medido en los dos primeros episodios
MINUTOS_MAXIMOS = 19.5
ACELERACION_MAXIMA = 10  # por ciento: más rápido sonaría forzado
FALLOS = (edge_tts.exceptions.EdgeTTSException, aiohttp.ClientError, TimeoutError)


class VozNoDisponible(RuntimeError):
    """El servicio de voz no contestó."""


def limpiar(texto: str) -> str:
    """Quita marcas de formato que la voz leería en alto."""
    sin_notas = re.sub(r"\s*\[\d+\]", "", texto)
    return re.sub(r"(?m)^[#*\-•]+\s+|[*_`#]", "", sin_notas).strip()


def duracion(tamano: int) -> int:
    return round(tamano / BYTES_POR_SEGUNDO)


def ritmo(texto: str) -> str:
    """Si el guion se pasa de 20 minutos, la voz habla un poco más rápido."""
    minutos = len(texto.split()) / PALABRAS_POR_MINUTO
    exceso = round((minutos / MINUTOS_MAXIMOS - 1) * 100)
    return f"+{min(max(exceso, 0), ACELERACION_MAXIMA)}%"


async def _sintetizar(texto: str) -> bytes:
    trozos = edge_tts.Communicate(texto, VOZ, rate=ritmo(texto)).stream()
    return b"".join([t["data"] async for t in trozos if t["type"] == "audio"])


async def _con_reintentos(texto: str) -> bytes:
    for intento in range(1, INTENTOS + 1):
        try:
            return await _sintetizar(texto)
        except FALLOS as error:
            print(f"AVISO voz intento={intento} error={type(error).__name__}")
            await asyncio.sleep(ESPERA * intento)
    raise VozNoDisponible("El servicio de voz no respondió después de varios intentos.")


def grabar(texto: str, destino: Path) -> int:
    """Guarda el MP3 y devuelve su tamaño en bytes."""
    audio = asyncio.run(_con_reintentos(limpiar(texto)))
    destino.parent.mkdir(parents=True, exist_ok=True)
    return destino.write_bytes(audio)
