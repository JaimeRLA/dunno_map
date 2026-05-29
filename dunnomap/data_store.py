"""Capa de acceso a datos: lee y escribe los sitios en data/sitios.csv con pandas."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

import pandas as pd

# Ruta al CSV (data/sitios.csv en la raíz del proyecto).
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sitios.csv"

# Columnas del modelo. Orden estable para que el CSV sea legible a mano.
COLUMNS = [
    "id",
    "ciudad",  # ciudad o zona (ayuda a ubicar el restaurante por nombre)
    "categoria",  # tipo / categoría del local
    "nombre",  # nombre del restaurante
    "precio",  # precio medio por persona en €
    "local",  # nota del local/ambiente (0-10)
    "calidad",  # nota de la calidad de la comida (0-10)
    "precio_cantidad",  # nota de relación precio/cantidad (0-10)
    "notas",
    "tipo",  # "visitado" | "deseo"
    "lat",
    "lon",
]

# Notas que se promedian para la valoración global (0-10).
COLUMNAS_NOTA = ["local", "calidad", "precio_cantidad"]

TIPOS_VALIDOS = {"visitado", "deseo"}

# Serializamos las escrituras: el CSV es la única fuente de verdad y puede haber
# varias peticiones a la vez.
_write_lock = Lock()


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUMNS)


def load() -> pd.DataFrame:
    """Carga todos los sitios. Si el archivo no existe, devuelve un frame vacío."""
    if not DATA_PATH.exists():
        return _empty_frame()

    df = pd.read_csv(DATA_PATH)

    # Garantiza que todas las columnas existen aunque el CSV sea antiguo.
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = pd.NA

    df = df[COLUMNS]

    # Tipos numéricos coherentes (coerce convierte lo inválido en NaN).
    df["id"] = pd.to_numeric(df["id"], errors="coerce").astype("Int64")
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    for col in ["precio", *COLUMNAS_NOTA]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def nota_media(row) -> float | None:
    """Media de las notas disponibles (Local/Calidad/Precio-Cantidad), 0-10."""
    valores = [row[c] for c in COLUMNAS_NOTA if pd.notna(row[c])]
    if not valores:
        return None
    return round(sum(valores) / len(valores), 1)


def save(df: pd.DataFrame) -> None:
    """Persiste el frame completo en disco de forma atómica."""
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _write_lock:
        tmp = DATA_PATH.with_suffix(".csv.tmp")
        df[COLUMNS].to_csv(tmp, index=False)
        tmp.replace(DATA_PATH)


def _next_id(df: pd.DataFrame) -> int:
    if df.empty or df["id"].isna().all():
        return 1
    return int(df["id"].max()) + 1


def add_site(site: dict) -> int:
    """Añade un sitio nuevo y devuelve su id. `site` debe traer lat/lon ya resueltos."""
    df = load()
    new_id = _next_id(df)
    record = {col: site.get(col) for col in COLUMNS}
    record["id"] = new_id
    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    save(df)
    return new_id


def update_site(site_id: int, changes: dict) -> bool:
    """Actualiza los campos indicados de un sitio. Devuelve False si no existe."""
    df = load()
    mask = df["id"] == site_id
    if not mask.any():
        return False
    for key, value in changes.items():
        if key in COLUMNS and key != "id":
            df.loc[mask, key] = value
    save(df)
    return True


def delete_site(site_id: int) -> bool:
    """Borra un sitio por id. Devuelve False si no existía."""
    df = load()
    mask = df["id"] == site_id
    if not mask.any():
        return False
    df = df[~mask]
    save(df)
    return True


def get_site(site_id: int) -> dict | None:
    """Devuelve un sitio como dict, o None si no existe."""
    df = load()
    row = df[df["id"] == site_id]
    if row.empty:
        return None
    return row.iloc[0].to_dict()
