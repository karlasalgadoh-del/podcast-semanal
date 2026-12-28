"""Las "fichas" que se pasan las piezas del programa entre sí."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Fuente:
    """Una dirección permitida de fuentes.toml."""

    bloque: str
    nombre: str
    grupo: str
    tipo: str
    url: str


@dataclass(frozen=True)
class Noticia:
    """Un titular con su resumen, su fecha y su enlace."""

    bloque: str
    fuente: str
    grupo: str
    tipo: str
    titulo: str
    resumen: str
    enlace: str
    fecha: str


@dataclass(frozen=True)
class Tema:
    """Un asunto de la semana y las noticias que lo confirman."""

    titulo: str
    noticias: list[Noticia]


@dataclass(frozen=True)
class Carta:
    """Una carta de Warren Buffett ya convertida en texto."""

    ano: int
    url: str
    texto: str


@dataclass(frozen=True)
class Enlace:
    """Una fuente citada en un episodio."""

    nombre: str
    url: str


@dataclass(frozen=True)
class Episodio:
    """Todo lo que la app de podcasts necesita saber de un episodio."""

    fecha: str
    titulo: str
    carta: int
    archivo: str
    bytes: int
    segundos: int
    fuentes: list[Enlace]
    publicado: str = ""
