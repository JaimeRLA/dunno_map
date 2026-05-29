"""Geocodificación a coordenadas usando Geopy (Nominatim/OpenStreetMap).

DunnoMap ubica los restaurantes por su nombre (no por dirección): buscamos
"<nombre del restaurante>, <ciudad>" en OpenStreetMap.
"""

from __future__ import annotations

from functools import lru_cache

import logging

from geopy.exc import GeocoderServiceError, GeocoderTimedOut
from geopy.geocoders import Nominatim

from . import places

logger = logging.getLogger(__name__)

# Último motivo por el que Google no se usó (None = sin problema). Lo lee la app
# para avisar al usuario en pantalla. Sirve para un uso local de un solo usuario.
_ultimo_aviso_google: str | None = None


def ultimo_aviso_google() -> str | None:
    """Devuelve el último aviso de Google (error de config o tope) o None."""
    return _ultimo_aviso_google

# Nominatim exige un user_agent identificativo en sus condiciones de uso.
_geolocator = Nominatim(user_agent="dunnomap/0.1 (personal restaurant map)")


@lru_cache(maxsize=512)
def geocode(consulta: str) -> tuple[float, float] | None:
    """Convierte una consulta de texto en (lat, lon). None si no se encuentra.

    El resultado se cachea en memoria para no repetir peticiones a Nominatim
    (que limita a ~1 req/s) durante la misma ejecución.
    """
    consulta = (consulta or "").strip()
    if not consulta:
        return None

    try:
        location = _geolocator.geocode(consulta, timeout=10)
    except (GeocoderTimedOut, GeocoderServiceError):
        return None

    if location is None:
        return None
    return (location.latitude, location.longitude)


def geocode_restaurante(nombre: str, ciudad: str = "") -> tuple[float, float] | None:
    """Busca un restaurante por su nombre (y ciudad si se indica)."""
    nombre = (nombre or "").strip()
    ciudad = (ciudad or "").strip()
    if not nombre:
        return None
    consulta = f"{nombre}, {ciudad}" if ciudad else nombre
    return geocode(consulta)


@lru_cache(maxsize=256)
def _candidatos(consulta: str, limit: int) -> tuple[tuple[str, float, float], ...]:
    try:
        resultados = _geolocator.geocode(
            consulta, exactly_one=False, limit=limit, addressdetails=True, timeout=10
        )
    except (GeocoderTimedOut, GeocoderServiceError):
        return ()
    if not resultados:
        return ()
    return tuple((r.address, r.latitude, r.longitude) for r in resultados)


def geocode_candidatos(nombre: str, ciudad: str = "", limit: int = 10) -> list[dict]:
    """Devuelve hasta `limit` ubicaciones posibles para un restaurante.

    Usa Google Places si hay API key (mejores resultados para restaurantes);
    si no, recae en OpenStreetMap/Nominatim. Cada candidato es
    {"nombre", "label", "lat", "lon"}.
    """
    global _ultimo_aviso_google
    _ultimo_aviso_google = None

    nombre = (nombre or "").strip()
    ciudad = (ciudad or "").strip()
    if not nombre:
        return []

    # Fuente principal: Google Places (si está configurada).
    if places.disponible():
        try:
            resultados = places.buscar(nombre, ciudad, limit)
            if resultados:
                return resultados
            _ultimo_aviso_google = "Google no encontró ese restaurante; se probó con OpenStreetMap."
        except places.LimitExceeded as exc:
            _ultimo_aviso_google = str(exc)
            logger.warning("Tope de Google alcanzado: %s", exc)
        except places.PlacesError as exc:
            _ultimo_aviso_google = f"Google no respondió: {exc}"
            logger.warning("Google Places falló, usando OpenStreetMap: %s", exc)

    # Fallback: OpenStreetMap / Nominatim.
    consulta = f"{nombre}, {ciudad}" if ciudad else nombre
    return [
        {"nombre": "", "label": label, "lat": lat, "lon": lon}
        for (label, lat, lon) in _candidatos(consulta, limit)
    ]
