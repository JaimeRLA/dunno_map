"""Sistema de recomendación: puntúa los sitios de la bucket list según tu perfil.

La idea: un sitio "deseo" es más recomendable si está cerca de lugares que ya
visitaste y valoraste alto, y aún más si comparte categoría con tus favoritos.
Todo se calcula con los datos locales (sin APIs externas).
"""

from __future__ import annotations

import pandas as pd
from haversine import haversine

from . import data_store

# A partir de esta nota consideramos que un sitio visitado es "favorito".
# A partir de esta nota media (0-10) consideramos un restaurante "favorito".
NOTA_FAVORITO = 8.0

# Pesos del score final.
PESO_CATEGORIA = 50.0  # bonus si la categoría coincide con un favorito
PESO_PROXIMIDAD = 50.0  # cuánto pesa estar cerca de un favorito
DISTANCIA_REFERENCIA_KM = 50.0  # a esta distancia la proximidad aporta ~0


def _coords_validas(row: pd.Series) -> bool:
    return pd.notna(row["lat"]) and pd.notna(row["lon"])


def recomendar(df: pd.DataFrame) -> list[dict]:
    """Devuelve los sitios 'deseo' ordenados de más a menos recomendable.

    Cada elemento es un dict con los datos del sitio más `score` (0-100) y
    `motivo` (texto explicativo para mostrar en el popup del mapa).
    """
    if df.empty:
        return []

    visitados = df[df["tipo"] == "visitado"].copy()
    visitados["_nota"] = visitados.apply(data_store.nota_media, axis=1)
    favoritos = visitados[visitados["_nota"].notna() & (visitados["_nota"] >= NOTA_FAVORITO)]
    favoritos = favoritos[favoritos.apply(_coords_validas, axis=1)]

    deseos = df[df["tipo"] == "deseo"]
    deseos = deseos[deseos.apply(_coords_validas, axis=1)]

    if deseos.empty:
        return []

    # Categorías que claramente te gustan (aparecen entre tus favoritos).
    categorias_favoritas = set(favoritos["categoria"].dropna().str.lower())

    recomendaciones: list[dict] = []
    for _, deseo in deseos.iterrows():
        score, motivo = _evaluar(deseo, favoritos, categorias_favoritas)
        site = deseo.to_dict()
        site["score"] = round(score, 1)
        site["motivo"] = motivo
        recomendaciones.append(site)

    recomendaciones.sort(key=lambda s: s["score"], reverse=True)
    return recomendaciones


def _evaluar(
    deseo: pd.Series,
    favoritos: pd.DataFrame,
    categorias_favoritas: set[str],
) -> tuple[float, str]:
    motivos: list[str] = []

    # 1) Afinidad de categoría.
    categoria = str(deseo.get("categoria") or "").lower()
    if categoria and categoria in categorias_favoritas:
        score_categoria = PESO_CATEGORIA
        motivos.append(f"coincide con tus favoritos de «{categoria}»")
    else:
        score_categoria = 0.0

    # 2) Proximidad al favorito más cercano.
    score_proximidad = 0.0
    if not favoritos.empty:
        destino = (float(deseo["lat"]), float(deseo["lon"]))
        distancias = favoritos.apply(
            lambda fav: haversine(destino, (float(fav["lat"]), float(fav["lon"]))),
            axis=1,
        )
        dist_min = float(distancias.min())
        # Proximidad lineal: 0 km -> peso completo, >=referencia -> 0.
        factor = max(0.0, 1.0 - dist_min / DISTANCIA_REFERENCIA_KM)
        score_proximidad = PESO_PROXIMIDAD * factor
        if dist_min < DISTANCIA_REFERENCIA_KM:
            cercano = favoritos.loc[distancias.idxmin(), "nombre"]
            motivos.append(f"a {dist_min:.1f} km de «{cercano}» (que te encantó)")

    motivo = "; ".join(motivos) if motivos else "en tu lista de pendientes"
    return score_categoria + score_proximidad, motivo.capitalize()
