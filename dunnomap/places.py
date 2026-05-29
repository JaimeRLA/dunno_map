"""Búsqueda de restaurantes con la Google Places API (Text Search - New).

Devuelve varios candidatos para que el usuario elija el correcto cuando hay
más de un sitio con el mismo nombre (p. ej. varias sucursales de "Bizzo").

Requiere una API key de Google Cloud con la "Places API (New)" y facturación
activada, leída de la variable de entorno GOOGLE_MAPS_API_KEY.
"""

from __future__ import annotations

import datetime
import json
import os
import threading
from pathlib import Path

import requests

API_KEY_ENV = "GOOGLE_MAPS_API_KEY"
LIMIT_ENV = "GOOGLE_MAPS_MONTHLY_LIMIT"
SEARCH_TEXT_URL = "https://places.googleapis.com/v1/places:searchText"

# Solo pedimos los campos que necesitamos (reduce coste y respuesta).
FIELD_MASK = "places.displayName,places.formattedAddress,places.location"

# Tope mensual de llamadas a Google por defecto (conservador, muy por debajo de
# la capa gratuita). Se puede ajustar con GOOGLE_MAPS_MONTHLY_LIMIT.
DEFAULT_LIMIT = 500

# Contador persistente de llamadas (para no superar la capa gratuita y no pagar).
USAGE_PATH = Path(__file__).resolve().parent.parent / "data" / "places_usage.json"
_usage_lock = threading.Lock()


class PlacesError(Exception):
    """Error al consultar Google Places (clave inválida, API no habilitada, red...)."""


class LimitExceeded(PlacesError):
    """Se alcanzó el tope mensual de llamadas a Google; hay que usar el fallback."""


def disponible() -> bool:
    """True si hay una API key configurada."""
    return bool(os.environ.get(API_KEY_ENV))


def limite_mensual() -> int:
    """Tope de llamadas a Google al mes. 0 = sin tope. Lee GOOGLE_MAPS_MONTHLY_LIMIT."""
    try:
        return int(os.environ.get(LIMIT_ENV, DEFAULT_LIMIT))
    except (TypeError, ValueError):
        return DEFAULT_LIMIT


def _mes_actual() -> str:
    return datetime.date.today().strftime("%Y-%m")


def _leer_uso() -> dict:
    """Lee el contador del mes en curso (se reinicia al cambiar de mes)."""
    datos = {"mes": _mes_actual(), "contador": 0}
    if not USAGE_PATH.exists():
        return datos
    try:
        guardado = json.loads(USAGE_PATH.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return datos
    if guardado.get("mes") != _mes_actual():
        return datos  # mes nuevo -> contador a cero
    datos["contador"] = int(guardado.get("contador", 0))
    return datos


def uso_actual() -> int:
    """Número de llamadas a Google realizadas este mes."""
    return _leer_uso()["contador"]


def dentro_de_limite() -> bool:
    """True si todavía se pueden hacer llamadas a Google este mes."""
    tope = limite_mensual()
    if tope <= 0:
        return True  # sin tope
    return uso_actual() < tope


def _registrar_llamada() -> None:
    """Suma una llamada al contador del mes (de forma atómica)."""
    with _usage_lock:
        datos = _leer_uso()
        datos["contador"] += 1
        try:
            USAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
            USAGE_PATH.write_text(json.dumps(datos), encoding="utf-8")
        except OSError:
            pass


def buscar(nombre: str, ciudad: str = "", limit: int = 8) -> list[dict]:
    """Busca restaurantes por nombre (y ciudad). Devuelve candidatos.

    Cada candidato: {"nombre", "label" (dirección), "lat", "lon"}.
    Lanza PlacesError si la API responde con error.
    """
    nombre = (nombre or "").strip()
    if not nombre:
        return []

    key = os.environ.get(API_KEY_ENV)
    if not key:
        raise PlacesError("No hay GOOGLE_MAPS_API_KEY configurada.")

    # Tope de seguridad: nunca superar la capa gratuita (no pagar).
    if not dentro_de_limite():
        raise LimitExceeded(
            f"Alcanzado el tope mensual de {limite_mensual()} llamadas a Google. "
            "Se usa OpenStreetMap (gratis) hasta el próximo mes."
        )

    consulta = f"{nombre} {ciudad}".strip()
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": FIELD_MASK,
    }
    body = {
        "textQuery": consulta,
        "maxResultCount": limit,
        "languageCode": "es",
    }

    try:
        resp = requests.post(SEARCH_TEXT_URL, json=body, headers=headers, timeout=10)
    except requests.RequestException as exc:
        raise PlacesError(f"No se pudo conectar con Google Places: {exc}") from exc

    if resp.status_code != 200:
        detalle = ""
        try:
            detalle = resp.json().get("error", {}).get("message", "")
        except ValueError:
            detalle = resp.text[:200]
        raise PlacesError(f"Google Places devolvió {resp.status_code}: {detalle}")

    # Llamada facturable realizada con éxito: la contamos.
    _registrar_llamada()

    data = resp.json()
    candidatos: list[dict] = []
    for lugar in data.get("places", []):
        loc = lugar.get("location", {})
        lat, lon = loc.get("latitude"), loc.get("longitude")
        if lat is None or lon is None:
            continue
        candidatos.append(
            {
                "nombre": lugar.get("displayName", {}).get("text", nombre),
                "label": lugar.get("formattedAddress", ""),
                "lat": lat,
                "lon": lon,
            }
        )
    return candidatos
