"""Genera el mapa interactivo Folium con las tres capas de DunnoMap."""

from __future__ import annotations

from html import escape

import folium
import pandas as pd
from folium.plugins import MarkerCluster

from . import data_store, recommender

# Paleta coherente con el design system (ratings dorados, capas diferenciadas).
COLOR_VISITADO = "green"
COLOR_DESEO = "blue"
COLOR_RECOMENDADO = "orange"

# Centro por defecto (España) cuando aún no hay datos.
CENTRO_DEFECTO = (40.4168, -3.7038)
ZOOM_DEFECTO = 6


def _bloque_notas(row: pd.Series) -> str:
    """HTML con la nota media y el desglose de las tres valoraciones (0-10)."""
    media = data_store.nota_media(row)
    if media is None:
        return '<span style="color:#94a3b8; font-size:12px;">Sin valorar</span>'

    def linea(etiqueta: str, col: str) -> str:
        if pd.isna(row[col]):
            return ""
        return (
            f'<div style="display:flex; justify-content:space-between; font-size:12px; color:#475569;">'
            f'<span>{etiqueta}</span><span><strong>{row[col]:.1f}</strong></span></div>'
        )

    desglose = (
        linea("Local", "local")
        + linea("Calidad", "calidad")
        + linea("Precio/Cantidad", "precio_cantidad")
    )
    return (
        f'<span style="color:#a16207; font-size:16px; font-weight:700;">{media}/10</span>'
        f'<div style="margin:4px 0;">{desglose}</div>'
    )


def _bloque_precio(row: pd.Series) -> str:
    if pd.isna(row["precio"]):
        return ""
    return (
        f'<div style="font-size:12px; color:#16a34a; font-weight:600;">'
        f'≈ {row["precio"]:.2f} € / persona</div>'
    )


def _enlace_editar(row: pd.Series) -> str:
    """Enlace para editar el restaurante; rompe el iframe con target=_top."""
    if pd.isna(row["id"]):
        return ""
    return (
        f'<a href="/sitios/{int(row["id"])}/editar" target="_top" '
        f'style="display:inline-block; margin-top:6px; font-size:12px; '
        f'color:#2563eb; text-decoration:none;">✎ Editar</a>'
    )


def _popup_visitado(row: pd.Series) -> folium.Popup:
    notas = escape(str(row["notas"])) if pd.notna(row["notas"]) and str(row["notas"]).strip() else ""
    html = f"""
        <div style="font-family: 'Quicksand', sans-serif; min-width: 190px;">
          <strong style="font-size: 15px;">{escape(str(row['nombre']))}</strong><br>
          <span style="color:#475569; font-size:12px;">{escape(str(row['categoria']))} · {escape(str(row['ciudad']))}</span>
          <div style="margin-top:6px;">{_bloque_notas(row)}</div>
          {_bloque_precio(row)}
          {f'<p style="margin:6px 0 0; color:#334155;">{notas}</p>' if notas else ''}
          {_enlace_editar(row)}
        </div>
    """
    return folium.Popup(html, max_width=280)


def _popup_deseo(row: pd.Series) -> folium.Popup:
    notas = escape(str(row["notas"])) if pd.notna(row["notas"]) and str(row["notas"]).strip() else ""
    html = f"""
        <div style="font-family: 'Quicksand', sans-serif; min-width: 180px;">
          <strong style="font-size: 15px;">{escape(str(row['nombre']))}</strong><br>
          <span style="color:#475569; font-size:12px;">{escape(str(row['categoria']))} · {escape(str(row['ciudad']))}</span>
          {f'<p style="margin:6px 0; color:#334155;">{notas}</p>' if notas else ''}
          <small style="color:#2563eb;">Quiero ir</small><br>
          {_enlace_editar(row)}
        </div>
    """
    return folium.Popup(html, max_width=260)


def _popup_recomendado(site: dict) -> folium.Popup:
    html = f"""
        <div style="font-family: 'Quicksand', sans-serif; min-width: 200px;">
          <strong style="font-size: 15px;">{escape(str(site['nombre']))}</strong><br>
          <span style="color:#475569; font-size:12px;">{escape(str(site['categoria']))}</span>
          <p style="margin:6px 0; color:#334155;">{escape(str(site['motivo']))}</p>
          <small style="color:#c2410c;">Afinidad: {site['score']:.0f}/100</small>
        </div>
    """
    return folium.Popup(html, max_width=280)


def _centro(df: pd.DataFrame) -> tuple[tuple[float, float], int]:
    con_coords = df[df["lat"].notna() & df["lon"].notna()]
    if con_coords.empty:
        return CENTRO_DEFECTO, ZOOM_DEFECTO
    return (con_coords["lat"].mean(), con_coords["lon"].mean()), ZOOM_DEFECTO


def construir_mapa(df: pd.DataFrame) -> folium.Map:
    """Construye el mapa Folium con las capas Visitados, Deseos y Recomendados."""
    centro, zoom = _centro(df)
    mapa = folium.Map(location=centro, zoom_start=zoom, tiles="cartodbpositron")

    capa_visitados = folium.FeatureGroup(name="✓ Ya probados", show=True)
    capa_deseos = folium.FeatureGroup(name="◆ Quiero ir", show=True)
    capa_recomendados = folium.FeatureGroup(name="★ Recomendados", show=True)

    cluster_visitados = MarkerCluster().add_to(capa_visitados)

    visitados = df[(df["tipo"] == "visitado") & df["lat"].notna() & df["lon"].notna()]
    for _, row in visitados.iterrows():
        folium.Marker(
            location=(row["lat"], row["lon"]),
            popup=_popup_visitado(row),
            tooltip=str(row["nombre"]),
            icon=folium.Icon(color=COLOR_VISITADO, icon="ok-sign"),
        ).add_to(cluster_visitados)

    deseos = df[(df["tipo"] == "deseo") & df["lat"].notna() & df["lon"].notna()]
    for _, row in deseos.iterrows():
        folium.Marker(
            location=(row["lat"], row["lon"]),
            popup=_popup_deseo(row),
            tooltip=str(row["nombre"]),
            icon=folium.Icon(color=COLOR_DESEO, icon="heart"),
        ).add_to(capa_deseos)

    # Las recomendaciones son sitios "deseo" destacados con un círculo dorado
    # bajo el marcador, según su afinidad con tu perfil.
    recomendaciones = recommender.recomendar(df)
    for site in recomendaciones:
        if site["score"] <= 0:
            continue
        folium.CircleMarker(
            location=(site["lat"], site["lon"]),
            radius=10 + site["score"] / 10,
            color=COLOR_RECOMENDADO,
            fill=True,
            fill_color=COLOR_RECOMENDADO,
            fill_opacity=0.35,
            weight=2,
            popup=_popup_recomendado(site),
            tooltip=f"Recomendado: {site['nombre']}",
        ).add_to(capa_recomendados)

    capa_visitados.add_to(mapa)
    capa_deseos.add_to(mapa)
    capa_recomendados.add_to(mapa)
    folium.LayerControl(collapsed=False).add_to(mapa)

    return mapa


def mapa_html(df: pd.DataFrame) -> str:
    """Devuelve el HTML completo del mapa, listo para embeber en un iframe."""
    return construir_mapa(df).get_root().render()
