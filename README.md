# 📍 DunnoMap: Mapa Personal de Experiencias y Recomendaciones

Este proyecto es una herramienta interactiva desarrollada en **Python** que te permite visualizar tu mundo en tres dimensiones: dónde has estado (y qué te pareció), a dónde sueñas con ir, y qué lugares cercanos deberías descubrir según tus gustos.

---

## 🚀 Funcionalidades Principales

El mapa interactivo genera tres capas de información visual:

1.  **Historial de Visitas:** Marcadores con tus ratings personales (ej. 1-5 estrellas).
2.  **Lista de Deseos (Bucket List):** Sitios que tienes planeado visitar próximamente (marcados en un color distinto).
3.  **Sistema de Recomendación:** Sugerencias automáticas de lugares cercanos no visitados que coinciden con el perfil de tus sitios mejor valorados.

---

## 🛠️ Stack Tecnológico

Para que este mapa cobre vida, utilizamos las siguientes librerías:

* **Folium:** Para la renderización del mapa interactivo en formato HTML/Leaflet.
* **Pandas:** Para la gestión y limpieza de la base de datos de sitios.
* **Geopy:** Para calcular distancias entre coordenadas y geolocalización.
* **Haversine:** Para lógica de proximidad geográfica.

---

## 📁 Estructura del Proyecto

```text
.
├── app.py                  # App Flask: rutas (mapa, añadir, editar, borrar)
├── requirements.txt        # Dependencias
├── data/
│   └── sitios.csv          # Tu base de datos de lugares
├── dunnomap/               # Lógica de negocio
│   ├── data_store.py       # Lectura/escritura del CSV con pandas
│   ├── geocode.py          # Geocodificación de direcciones (Geopy)
│   ├── recommender.py      # Recomendaciones por proximidad (Haversine)
│   └── mapbuilder.py       # Generación del mapa Folium (3 capas)
├── templates/              # Plantillas HTML (Jinja2)
├── static/css/             # Estilos (design system ui-ux-pro-max)
└── README.md
```

---

## ▶️ Cómo ejecutarlo en local

```bash
# 1. Crear el entorno e instalar dependencias
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Arrancar la webapp
python app.py
```

Abre **http://127.0.0.1:5000** en el navegador.

> 🚀 **Para hostearla** en el futuro: usa un servidor WSGI de producción
> (`gunicorn app:app`) y define la variable de entorno `DUNNOMAP_SECRET`.