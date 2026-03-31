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
├── data/
│   └── sitios.csv       # Tu base de datos de lugares
├── main.py              # Script principal generador del mapa
├── utils/
│   └── recommender.py   # Lógica de recomendación basada en ratings
└── README.md