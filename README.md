# Podcast semanal

Herramienta que prepara cada lunes un episodio de audio de 15 a 20 minutos, en español de México, para aprender finanzas y seguir la actualidad.

## Contenido de cada episodio

1. **Cartas de Warren Buffett** (5 min): resumen de una carta a los accionistas de Berkshire Hathaway, de la más reciente a la más antigua.
2. **Geopolítica global** (5 min)
3. **México** (4 min)
4. **España** (4 min)

## Criterios

- Solo fuentes oficiales, verificadas y contrastadas.
- Episodio listo los lunes a las 6:30 (hora de España).
- Funciona con servicios gratuitos.

## Cómo escucharlo

Copia `https://karlasalgadoh-del.github.io/podcast-semanal/feed.xml` y pégalo en el buscador de Pocket Casts.

## Cómo funciona

Cada lunes, GitHub enciende un ordenador temporal que ejecuta `orquestador.py`. Es el director: llama a cada pieza en orden.

| Paso | Pieza | Qué hace |
| --- | --- | --- |
| 1 | `noticias.py` | Cada noche guarda los titulares de las fuentes permitidas. |
| 2 | `agentes/buffett.py` | Descarga la carta más reciente que aún no ha salido. |
| 3 | `agentes/investigador.py` | Elige los temas de la semana y descarta los que no están confirmados. |
| 4 | `agentes/guionista.py` | Escribe el guion con la duración pedida. |
| 5 | `agentes/verificador.py` | Compara el guion con las fuentes y quita lo que no esté respaldado. |
| 6 | `voz.py` | Graba el guion con una voz mexicana. |
| 7 | `feed.py` | Actualiza la lista de episodios que lee Pocket Casts. |

**La regla de las fuentes:** un tema necesita una fuente oficial o dos medios de grupos distintos. La lista está en `fuentes.toml`. La regla compara titulares y resúmenes, no los artículos completos.

## Qué puedes cambiar sin saber programar

- **Fuentes:** `fuentes.toml`
- **Minutos de cada bloque:** `MINUTOS` en `agentes/guionista.py`
- **Tono del guion:** `ESTILO` en `agentes/guionista.py`
- **Día y hora:** `.github/workflows/lunes.yml`

## Crear un episodio a mano

En GitHub: **Actions → Episodio del lunes → Run workflow**. Si ese día ya había episodio, lo sustituye.

## Aviso

Proyecto personal y educativo. Los resúmenes se generan con inteligencia artificial y pueden contener errores. No es asesoramiento financiero y no tiene relación con Berkshire Hathaway.
