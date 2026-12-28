import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import gemini

BIEN = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"ok": 1}'}]}}]}
CORTADA = {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": '{"o'}]}}]}


@pytest.fixture
def servidor():
    """Servidor local de verdad que contesta como lo haría Gemini."""
    respuestas, recibidas = [], []

    class Manejador(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            recibidas.append((self.path, self.headers["x-goog-api-key"]))
            codigo, cuerpo = respuestas.pop(0)
            self.send_response(codigo)
            self.end_headers()
            self.wfile.write(json.dumps(cuerpo).encode())

        def log_message(self, *_):
            """Sin ruido en las pruebas."""

    web = HTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{web.server_port}", respuestas, recibidas
    web.shutdown()
    web.server_close()


@pytest.fixture(autouse=True)
def sin_pausas(monkeypatch):
    monkeypatch.setattr(gemini, "PAUSA", 0)
    monkeypatch.setattr(gemini, "PAUSA_FALLO", 0)


def cliente(url):
    return gemini.Gemini("clave-de-prueba", url=url, modelos=("uno", "dos"), esperas=(0, 0, 0))


def test_devuelve_el_json_y_manda_la_clave_en_la_cabecera(servidor):
    url, respuestas, recibidas = servidor
    respuestas.append((200, BIEN))
    assert cliente(url).preguntar("rol", "tarea", {}) == {"ok": 1}
    ruta, clave = recibidas[0]
    assert clave == "clave-de-prueba" and "clave" not in ruta


@pytest.mark.parametrize("fallo", [(429, {}), (404, {}), (503, {}), (200, CORTADA), (200, {})])
def test_si_un_modelo_falla_prueba_con_el_siguiente(servidor, fallo):
    url, respuestas, recibidas = servidor
    respuestas.extend([fallo, (200, BIEN)])
    assert cliente(url).preguntar("rol", "tarea", {}) == {"ok": 1}
    assert "dos" in recibidas[1][0]


def test_si_google_esta_saturado_insiste_en_rondas_posteriores(servidor):
    url, respuestas, recibidas = servidor
    respuestas.extend([(503, {})] * 4 + [(200, BIEN)])
    assert cliente(url).preguntar("rol", "tarea", {}) == {"ok": 1}
    assert len(recibidas) == 5


def test_la_paciencia_total_deja_margen_para_las_seis_y_media():
    assert 20 * 60 <= sum(gemini.ESPERAS) <= 45 * 60


def test_si_todo_falla_avisa_sin_ensenar_la_clave(servidor):
    url, respuestas, _ = servidor
    respuestas.extend([(400, {"error": "clave-de-prueba"})] * 6)
    with pytest.raises(gemini.GeminiNoDisponible) as error:
        cliente(url).preguntar("rol", "tarea", {})
    assert "clave-de-prueba" not in str(error.value)


def test_sin_clave_se_detiene_al_principio():
    with pytest.raises(gemini.GeminiNoDisponible):
        gemini.Gemini("")


def test_un_modelo_que_falla_dos_veces_pasa_al_final(servidor):
    url, respuestas, recibidas = servidor
    respuestas.extend([(503, {}), (200, BIEN), (503, {}), (200, BIEN), (200, BIEN)])
    uno_y_dos = cliente(url)
    for _ in range(3):
        uno_y_dos.preguntar("rol", "tarea", {})
    assert ["uno" in ruta for ruta, _ in recibidas] == [True, False, True, False, False]
