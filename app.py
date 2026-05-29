"""DunnoMap — webapp Flask: mapa personal de experiencias y recomendaciones."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

# Carga variables de .env (p. ej. GOOGLE_MAPS_API_KEY) antes de usar los módulos.
load_dotenv()

from dunnomap import data_store, geocode, mapbuilder, places, recommender  # noqa: E402

app = Flask(__name__)
app.secret_key = os.environ.get("DUNNOMAP_SECRET", "dev-secret-cambiar-en-produccion")


@app.context_processor
def _estado_places() -> dict:
    """Expone a las plantillas el estado de Google Places (fuente y uso del mes)."""
    if not places.disponible():
        return {"places_activo": False}
    return {
        "places_activo": True,
        "places_uso": places.uso_actual(),
        "places_limite": places.limite_mensual(),
    }

# Tipos de cocina (categorías de restaurante).
CATEGORIAS = [
    "español",
    "italiano",
    "japonés",
    "asiático",
    "mexicano",
    "mediterráneo",
    "americano",
    "vegetariano",
    "tapas",
    "mariscería",
    "creativo",
    "otro",
]


@app.route("/")
def index():
    """Página principal: mapa + paneles laterales con estadísticas y recomendaciones."""
    df = data_store.load()
    visitados = df[df["tipo"] == "visitado"]
    deseos = df[df["tipo"] == "deseo"]
    recomendaciones = [r for r in recommender.recomendar(df) if r["score"] > 0][:5]

    notas = visitados.apply(data_store.nota_media, axis=1).dropna() if not visitados.empty else []
    stats = {
        "visitados": int(len(visitados)),
        "deseos": int(len(deseos)),
        "nota_media": round(float(notas.mean()), 1) if len(notas) else None,
    }
    return render_template(
        "index.html",
        stats=stats,
        recomendaciones=recomendaciones,
    )


@app.route("/mapa.html")
def mapa():
    """Devuelve solo el HTML del mapa Folium (se embebe en un iframe)."""
    df = data_store.load()
    return Response(mapbuilder.mapa_html(df), mimetype="text/html")


@app.route("/sitios")
def listar_sitios():
    """Tabla con todos los sitios para gestionarlos (editar / borrar)."""
    df = data_store.load()
    df = df.sort_values(["tipo", "ciudad", "nombre"])
    sitios = []
    for _, row in df.iterrows():
        registro = row.to_dict()
        registro["nota"] = data_store.nota_media(row)
        sitios.append(registro)
    return render_template("sitios.html", sitios=sitios)


@app.route("/sitios/nuevo", methods=["GET", "POST"])
def nuevo_sitio():
    """Formulario para añadir un restaurante. Si hay varias ubicaciones, deja elegir."""
    if request.method == "POST":
        datos = _leer_formulario()
        return _guardar_o_elegir(datos, url_for("nuevo_sitio"), accion="Añadir")

    return render_template(
        "form.html",
        categorias=CATEGORIAS,
        sitio={"tipo": "visitado"},
        accion="Añadir",
    )


@app.route("/sitios/<int:site_id>/editar", methods=["GET", "POST"])
def editar_sitio(site_id: int):
    sitio = data_store.get_site(site_id)
    if sitio is None:
        flash("Ese restaurante no existe.", "error")
        return redirect(url_for("listar_sitios"))

    if request.method == "POST":
        datos = _leer_formulario()
        return _guardar_o_elegir(
            datos, url_for("editar_sitio", site_id=site_id), accion="Guardar", site_id=site_id
        )

    return render_template(
        "form.html",
        categorias=CATEGORIAS,
        sitio=sitio,
        accion="Guardar",
    )


@app.route("/sitios/<int:site_id>/borrar", methods=["POST"])
def borrar_sitio(site_id: int):
    if data_store.delete_site(site_id):
        flash("Sitio eliminado.", "ok")
    else:
        flash("No se pudo eliminar (no existe).", "error")
    return redirect(url_for("listar_sitios"))


def _leer_formulario() -> dict:
    """Extrae y normaliza los campos del formulario."""
    tipo = request.form.get("tipo", "visitado").strip()

    def limpio(campo: str) -> str:
        return request.form.get(campo, "").strip()

    # Las notas y el precio solo tienen sentido para restaurantes ya visitados.
    def nota(campo: str):
        return _float_o_none(limpio(campo)) if tipo == "visitado" else None

    datos = {
        "nombre": limpio("nombre"),
        "categoria": limpio("categoria"),
        "ciudad": limpio("ciudad"),
        "precio": nota("precio"),
        "local": nota("local"),
        "calidad": nota("calidad"),
        "precio_cantidad": nota("precio_cantidad"),
        "lat": _float_o_none(limpio("lat")),
        "lon": _float_o_none(limpio("lon")),
        "tipo": tipo,
        "notas": limpio("notas"),
    }

    # Ubicación elegida en la pantalla de candidatos (radio "coords" = "lat,lon").
    coords = limpio("coords")
    if coords and (datos["lat"] is None or datos["lon"] is None):
        partes = coords.split(",")
        if len(partes) == 2:
            datos["lat"] = _float_o_none(partes[0])
            datos["lon"] = _float_o_none(partes[1])

    # Casilla "volver a localizar por nombre": ignora las coordenadas actuales
    # para forzar una nueva búsqueda.
    if request.form.get("relocalizar"):
        datos["lat"] = None
        datos["lon"] = None

    return datos


def _float_o_none(valor: str):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


SIN_RESULTADOS = (
    "No encontré ese restaurante. Prueba a añadir la ciudad, afina el "
    "nombre, o introduce latitud y longitud manualmente."
)


def _resolver_coordenadas(datos: dict):
    """Resuelve la ubicación de `datos`. Devuelve una tupla (estado, payload):

    - ("ok", None)             -> datos ya trae lat/lon (rellenadas si hizo falta).
    - ("varios", candidatos)   -> hay que pedir al usuario que elija.
    - ("error", mensaje)       -> falta el nombre o no se encontró nada.
    """
    if not datos["nombre"]:
        return "error", "El nombre del restaurante es obligatorio."

    if datos["lat"] is not None and datos["lon"] is not None:
        return "ok", None

    candidatos = geocode.geocode_candidatos(datos["nombre"], datos.get("ciudad", ""))
    if len(candidatos) == 1:
        datos["lat"] = candidatos[0]["lat"]
        datos["lon"] = candidatos[0]["lon"]
        return "ok", None
    if len(candidatos) > 1:
        return "varios", candidatos

    return "error", SIN_RESULTADOS


def _guardar_o_elegir(datos: dict, accion_url: str, accion: str, site_id=None):
    """Lógica común a añadir/editar: resuelve la ubicación y guarda, o pide elegir.

    Devuelve la respuesta Flask correspondiente (redirect o render).
    """
    estado, payload = _resolver_coordenadas(datos)

    # Si Google falló o se agotó el cupo, avisamos (no bloquea: se usó OSM).
    aviso = geocode.ultimo_aviso_google()
    if aviso:
        flash(aviso, "warning")

    if estado == "error":
        flash(payload, "error")
        if site_id is not None:
            datos["id"] = site_id
        return render_template(
            "form.html", categorias=CATEGORIAS, sitio=datos, accion=accion
        )

    if estado == "varios":
        return render_template(
            "elegir_ubicacion.html",
            candidatos=payload,
            datos=datos,
            accion_url=accion_url,
            accion=accion,
        )

    # estado == "ok": ya tenemos coordenadas
    if site_id is None:
        data_store.add_site(datos)
        flash(f"«{datos['nombre']}» añadido al mapa.", "ok")
    else:
        data_store.update_site(site_id, datos)
        flash(f"«{datos['nombre']}» actualizado.", "ok")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
