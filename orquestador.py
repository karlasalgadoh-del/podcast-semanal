"""EL DIRECTOR: llama a cada agente en orden y publica el episodio del lunes.

Buffett -> noticias -> investigadores -> guionista -> verificador -> voz -> feed
"""

import os
from datetime import UTC, datetime, timedelta

import feed
import noticias
import voz
from agentes import buffett, guionista, investigador, verificador
from gemini import Cerebro, Gemini
from modelos import Carta, Enlace, Episodio, Tema

GUIONES = feed.RAIZ / "datos" / "guiones"
MIN_SEGUNDOS, MAX_SEGUNDOS = 15 * 60, 20 * 60

SALUDO = (
    "Hola, te doy la bienvenida a tu podcast semanal. Hoy tenemos una carta de Warren Buffett, "
    "y después las noticias de la semana en el mundo, en México y en España."
)
PASOS = {
    "buffett": "Empezamos con la carta de la semana.",
    "mundo": "Pasamos ahora a las noticias del mundo.",
    "mexico": "Seguimos con México.",
    "espana": "Y terminamos con España.",
}
DESPEDIDA = (
    "Hasta aquí el episodio de hoy. Este guion y esta voz se generaron con inteligencia artificial "
    "y pueden contener errores. En las notas del episodio tienes los enlaces a las fuentes. "
    "Nada de lo que has oído es una recomendación de inversión. Nos escuchamos el próximo lunes."
)


def fecha_madrid(ahora: datetime) -> str:
    return ahora.astimezone(feed.MADRID).date().isoformat()


def fecha_episodio(ahora: datetime, evento: str) -> str:
    """El reloj prepara siempre el episodio del lunes, aunque arranque el domingo o con retraso."""
    if evento != "schedule":
        return fecha_madrid(ahora)
    manana = ahora.astimezone(feed.MADRID).date() + timedelta(days=1)
    return (manana - timedelta(days=manana.weekday())).isoformat()


def cartas_usadas(episodios: list[Episodio], fecha: str) -> set[int]:
    """Las cartas de otros días. Así, repetir un día usa la misma carta."""
    return {e.carta for e in episodios if e.fecha != fecha}


def hay_que_crear(episodios: list[Episodio], fecha: str, evento: str) -> bool:
    """El reloj suena dos veces por si la primera falla: la segunda no repite el trabajo."""
    return evento != "schedule" or all(e.fecha != fecha for e in episodios)


def montar_guion(bloques: dict[str, str]) -> str:
    partes = [f"{paso}\n\n{bloques[nombre]}" for nombre, paso in PASOS.items()]
    return "\n\n".join([SALUDO, *partes, DESPEDIDA])


def fuentes_citadas(carta: Carta, temas: list[Tema]) -> list[Enlace]:
    primera = Enlace(f"Carta de Warren Buffett del ejercicio {carta.ano}", carta.url)
    citadas = [Enlace(f"{n.fuente}: {n.titulo}", n.enlace) for t in temas for n in t.noticias]
    return list(dict.fromkeys([primera, *citadas]))


def bloque_carta(gemini: Cerebro, carta: Carta) -> str:
    guion = guionista.escribir_carta(gemini, carta)
    return verificador.revisar(gemini, guion, carta.texto)


def bloque_noticias(gemini: Cerebro, bloque: str, temas: list[Tema]) -> str:
    guion = guionista.escribir_noticias(gemini, bloque, temas)
    if not temas:
        return guion
    return verificador.revisar(gemini, guion, guionista.material_noticias(temas))


def investigar_todo(gemini: Cerebro) -> dict[str, list[Tema]]:
    recogidas = noticias.recolectar()
    return {
        bloque: investigador.investigar(
            gemini, bloque, [n for n in recogidas if n.bloque == bloque]
        )
        for bloque in investigador.ENCARGOS
    }


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def grabar_episodio(guion: str, fecha: str, carta: Carta, fuentes: list[Enlace]) -> Episodio:
    GUIONES.mkdir(parents=True, exist_ok=True)
    (GUIONES / f"{fecha}.txt").write_text(guion + "\n", encoding="utf-8")
    archivo = f"{fecha}.mp3"
    tamano = voz.grabar(guion, feed.AUDIOS / archivo)
    segundos = voz.duracion(tamano)
    if not MIN_SEGUNDOS <= segundos <= MAX_SEGUNDOS:
        print(f"::warning::El episodio dura {segundos // 60} minutos, fuera de 15 a 20.")
    titulo = f"{fecha}: carta de Buffett de {carta.ano}, mundo, México y España"
    return Episodio(fecha, titulo, carta.ano, archivo, tamano, segundos, fuentes, _ahora())


def crear_episodio(gemini: Cerebro, episodios: list[Episodio], fecha: str) -> Episodio:
    carta = buffett.carta_de_la_semana(cartas_usadas(episodios, fecha))
    temas = investigar_todo(gemini)
    bloques = {"buffett": bloque_carta(gemini, carta)}
    bloques |= {b: bloque_noticias(gemini, b, lista) for b, lista in temas.items()}
    fuentes = fuentes_citadas(carta, [t for lista in temas.values() for t in lista])
    return grabar_episodio(montar_guion(bloques), fecha, carta, fuentes)


def principal() -> None:
    evento = os.environ.get("EVENTO", "")
    fecha, episodios = fecha_episodio(datetime.now(UTC), evento), feed.cargar()
    if not hay_que_crear(episodios, fecha, evento):
        print(f"INFO episodio={fecha} ya existe")
        return
    gemini = Gemini(os.environ.get("GEMINI_API_KEY", ""))
    episodio = crear_episodio(gemini, episodios, fecha)
    feed.publicar(feed.anadir(episodios, episodio))
    print(f"INFO episodio={fecha} segundos={episodio.segundos} carta={episodio.carta}")


if __name__ == "__main__":
    principal()
