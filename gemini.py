"""El "cerebro": envía un encargo a Gemini (Google) y devuelve su respuesta ordenada."""

import json
import time
from typing import Any, Protocol

import requests

URL = "https://generativelanguage.googleapis.com"
# Si el primer modelo está ocupado o deja de existir, se prueba con el siguiente.
MODELOS = (
    "gemini-3.8-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
)
# El plan gratuito permite pocas preguntas por minuto: se espera entre una y otra.
PAUSA = 15
VUELTAS = 2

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
        pausa: float = PAUSA,
    ) -> None:
        if not clave:
            raise GeminiNoDisponible("Falta el secreto GEMINI_API_KEY en GitHub.")
        self._cabecera = {"x-goog-api-key": clave}
        self._url, self._modelos, self._pausa = url, modelos, pausa

    def preguntar(self, instrucciones: str, tarea: str, esquema: Respuesta) -> Respuesta:
        cuerpo = _cuerpo(instrucciones, tarea, esquema)
        for modelo in self._modelos * VUELTAS:
            respuesta = self._intentar(modelo, cuerpo)
            time.sleep(self._pausa)
            if respuesta is not None:
                return respuesta
        raise GeminiNoDisponible("Ningún modelo de Gemini respondió. Mira los avisos anteriores.")

    def _intentar(self, modelo: str, cuerpo: Respuesta) -> Respuesta | None:
        """Una pregunta a un modelo. Nunca escribe la clave ni el detalle del error."""
        direccion = f"{self._url}/v1beta/models/{modelo}:generateContent"
        try:
            web = requests.post(direccion, json=cuerpo, headers=self._cabecera, timeout=300)
            web.raise_for_status()
            leida = _leer(web.json())
        except requests.RequestException as error:
            codigo = getattr(error.response, "status_code", type(error).__name__)
            print(f"AVISO modelo={modelo} error={codigo}")
            return None
        print(f"INFO modelo={modelo} respuesta_completa={leida is not None}")
        return leida
