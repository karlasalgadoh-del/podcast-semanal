"""El "cerebro": envía un encargo a Gemini (Google) y devuelve su respuesta ordenada."""

import json
import time
from collections import Counter
from typing import Any, Protocol

import requests

URL = "https://generativelanguage.googleapis.com"
# Si el primer modelo está ocupado o deja de existir, se prueba con el siguiente.
# Todos estos tienen plan gratuito; van de mejor a más sencillo.
MODELOS = (
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
)
# El plan gratuito permite pocas preguntas por minuto: se espera entre una y otra.
PAUSA = 15
PAUSA_FALLO = 3
# Google se satura a ratos. Si fallan todos los modelos, se espera cada vez más (segundos).
# Segundos que se espera una respuesta antes de probar otro modelo.
LIMITE = 150
# Un modelo que falla tantas veces pasa a ser el último en probarse.
MAX_FALLOS = 2
ESPERAS = (0, 60, 180, 300, 480, 600)

Respuesta = dict[str, Any]


class GeminiNoDisponible(RuntimeError):
    """Ningún modelo pudo contestar."""


class Cerebro(Protocol):
    """Lo único que un agente necesita: poder preguntar."""

    def preguntar(self, instrucciones: str, tarea: str, esquema: Respuesta) -> Respuesta: ...


def _cuerpo(instrucciones: str, tarea: str, esquema: Respuesta) -> Respuesta:
    return {
        "systemInstruction": {"parts": [{"text": instrucciones}]},
        "contents": [{"role": "user", "parts": [{"text": tarea}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": esquema,
        },
    }


def _leer(datos: Respuesta) -> Respuesta | None:
    """Devuelve el JSON del modelo, o None si llegó vacío o cortado."""
    candidato = next(iter(datos.get("candidates", [])), {})
    if candidato.get("finishReason") != "STOP":
        return None
    partes = candidato.get("content", {}).get("parts", [])
    texto = "".join(p.get("text", "") for p in partes if not p.get("thought"))
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return None


class Gemini:
    def __init__(
        self,
        clave: str,
        url: str = URL,
        modelos: tuple[str, ...] = MODELOS,
        esperas: tuple[int, ...] = ESPERAS,
    ) -> None:
        if not clave:
            raise GeminiNoDisponible("Falta el secreto GEMINI_API_KEY en GitHub.")
        self._cabecera = {"x-goog-api-key": clave}
        self._url, self._modelos, self._esperas = url, modelos, esperas
        self._fallos: Counter[str] = Counter()

    def preguntar(self, instrucciones: str, tarea: str, esquema: Respuesta) -> Respuesta:
        cuerpo = _cuerpo(instrucciones, tarea, esquema)
        for espera in self._esperas:
            time.sleep(espera)
            respuesta = self._ronda(cuerpo)
            if respuesta is not None:
                return respuesta
        raise GeminiNoDisponible("Ningún modelo de Gemini respondió. Mira los avisos anteriores.")

    def _por_orden(self) -> list[str]:
        """Los mejores primero, salvo los que hoy están fallando."""
        return sorted(self._modelos, key=lambda m: self._fallos[m] >= MAX_FALLOS)

    def _ronda(self, cuerpo: Respuesta) -> Respuesta | None:
        """Prueba los modelos uno a uno hasta que alguno contesta bien."""
        for modelo in self._por_orden():
            respuesta = self._intentar(modelo, cuerpo)
            if respuesta is not None:
                time.sleep(PAUSA)
                return respuesta
            self._fallos[modelo] += 1
            time.sleep(PAUSA_FALLO)
        return None

    def _intentar(self, modelo: str, cuerpo: Respuesta) -> Respuesta | None:
        """Una pregunta a un modelo. Nunca escribe la clave ni el detalle del error."""
        direccion = f"{self._url}/v1beta/models/{modelo}:generateContent"
        try:
            web = requests.post(direccion, json=cuerpo, headers=self._cabecera, timeout=LIMITE)
            web.raise_for_status()
            leida = _leer(web.json())
        except requests.RequestException as error:
            codigo = getattr(error.response, "status_code", type(error).__name__)
            print(f"AVISO modelo={modelo} error={codigo}")
            return None
        print(f"INFO modelo={modelo} respuesta_completa={leida is not None}")
        return leida
