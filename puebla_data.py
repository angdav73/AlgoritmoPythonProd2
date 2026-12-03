import io
import math
import urllib.parse
from typing import List, Dict, Tuple, Any, Optional
import numpy as np
import requests

try:
    import qrcode
    HAY_QRCODE = True
except ImportError:
    HAY_QRCODE = False


# 25 Nodos logísticos e industriales clave de la Zona Metropolitana de Puebla
PUNTOS_PUEBLA: List[Dict[str, Any]] = [
    {
        "id": 0,
        "nombre": "UTP - Almacén Central (Hub)",
        "categoria": "Hub Central",
        "lat": 19.0583,
        "lon": -98.1517,
        "demanda_paquetes": 0,
        "ventana_horaria": "06:00 - 20:00",
        "zona": "Oriente",
        "direccion": "Antiguo Camino a La Resurrección 1002-A, Puebla"
    },
    {
        "id": 1,
        "nombre": "Parque Industrial FINSA",
        "categoria": "Parque Industrial",
        "lat": 19.1245,
        "lon": -98.2436,
        "demanda_paquetes": 28,
        "ventana_horaria": "08:00 - 15:00",
        "zona": "Norte-Autopista",
        "direccion": "Autopista México-Puebla Km 115, Cuautlancingo"
    },
    {
        "id": 2,
        "nombre": "Planta Armadora Volkswagen",
        "categoria": "Industria Automotriz",
        "lat": 19.1302,
        "lon": -98.2489,
        "demanda_paquetes": 35,
        "ventana_horaria": "07:30 - 14:30",
        "zona": "Norte-Autopista",
        "direccion": "Km 116 Autopista México-Puebla, San Lorenzo Almecatla"
    },
    {
        "id": 3,
        "nombre": "Parque Industrial Puebla 2000",
        "categoria": "Parque Industrial",
        "lat": 19.0768,
        "lon": -98.1654,
        "demanda_paquetes": 22,
        "ventana_horaria": "08:00 - 16:00",
        "zona": "Norte",
        "direccion": "Av. 18 de Noviembre, Puebla"
    },
    {
        "id": 4,
        "nombre": "Central de Abasto de Puebla",
        "categoria": "Centro de Abasto",
        "lat": 19.0987,
        "lon": -98.1823,
        "demanda_paquetes": 40,
        "ventana_horaria": "04:00 - 10:00",
        "zona": "Norte-Autopista",
        "direccion": "Vía Corta a Santa Ana Chiautempan, Puebla"
    },
    {
        "id": 5,
        "nombre": "CAPU (Central de Autobuses)",
        "categoria": "Terminal Logística",
        "lat": 19.0718,
        "lon": -98.2045,
        "demanda_paquetes": 18,
        "ventana_horaria": "06:00 - 18:00",
        "zona": "Centro-Norte",
        "direccion": "Blvd. Carmen Serdán 199, Las Cuartillas, Puebla"
    },
    {
        "id": 6,
        "nombre": "Centro Histórico (Zócalo)",
        "categoria": "Comercio Urbano",
        "lat": 19.0437,
        "lon": -98.1983,
        "demanda_paquetes": 15,
        "ventana_horaria": "09:00 - 18:00",
        "zona": "Centro",
        "direccion": "Palacio Municipal, Av. Juan de Palafox y Mendoza, Puebla"
    },
    {
        "id": 7,
        "nombre": "Centro Comercial Angelópolis",
        "categoria": "Centro Comercial",
        "lat": 19.0325,
        "lon": -98.2325,
        "demanda_paquetes": 25,
        "ventana_horaria": "11:00 - 19:00",
        "zona": "Sur-Poniente",
        "direccion": "Blvd. del Niño Poblano 2510, Concepción de la Cruz"
    },
    {
        "id": 8,
        "nombre": "Ciudad Judicial Siglo XXI",
        "categoria": "Sector Público",
        "lat": 19.0064,
        "lon": -98.2612,
        "demanda_paquetes": 12,
        "ventana_horaria": "09:00 - 15:00",
        "zona": "Sur-Poniente",
        "direccion": "Periférico Ecológico 4000, San Andrés Cholula"
    },
    {
        "id": 9,
        "nombre": "Parque Ind. La Resurrección",
        "categoria": "Parque Industrial",
        "lat": 19.0831,
        "lon": -98.1402,
        "demanda_paquetes": 20,
        "ventana_horaria": "08:00 - 17:00",
        "zona": "Oriente",
        "direccion": "Corredor Industrial La Resurrección, Puebla"
    },
    {
        "id": 10,
        "nombre": "San Pedro Cholula (Centro)",
        "categoria": "Población Conurbada",
        "lat": 19.0622,
        "lon": -98.3045,
        "demanda_paquetes": 16,
        "ventana_horaria": "09:00 - 17:00",
        "zona": "Cholula",
        "direccion": "Calle 4 Pte., Centro, San Pedro Cholula"
    },
    {
        "id": 11,
        "nombre": "San Andrés Cholula (Zócalo)",
        "categoria": "Población Conurbada",
        "lat": 19.0531,
        "lon": -98.2978,
        "demanda_paquetes": 14,
        "ventana_horaria": "09:00 - 17:00",
        "zona": "Cholula",
        "direccion": "Av. 16 de Septiembre 102, Centro, San Andrés Cholula"
    },
    {
        "id": 12,
        "nombre": "Parque Ecológico Puebla",
        "categoria": "Punto Urbano",
        "lat": 19.0348,
        "lon": -98.1812,
        "demanda_paquetes": 10,
        "ventana_horaria": "08:00 - 16:00",
        "zona": "Centro",
        "direccion": "Calle 24 Sur s/n, Azcárate, Puebla"
    },
    {
        "id": 13,
        "nombre": "Galerías Serdán",
        "categoria": "Centro Comercial",
        "lat": 19.0792,
        "lon": -98.2256,
        "demanda_paquetes": 24,
        "ventana_horaria": "11:00 - 19:00",
        "zona": "Norte",
        "direccion": "Blvd. Hermanos Serdán 270, Posadas, Puebla"
    },
    {
        "id": 14,
        "nombre": "Triángulo Las Ánimas",
        "categoria": "Centro Comercial",
        "lat": 19.0416,
        "lon": -98.2281,
        "demanda_paquetes": 18,
        "ventana_horaria": "11:00 - 19:00",
        "zona": "Centro",
        "direccion": "Calle 39 Pte. 3515, Las Ánimas, Puebla"
    },
    {
        "id": 15,
        "nombre": "Hospital Traumatología Moreno Valle",
        "categoria": "Sector Salud",
        "lat": 19.0882,
        "lon": -98.2014,
        "demanda_paquetes": 8,
        "ventana_horaria": "07:00 - 20:00",
        "zona": "Norte-Autopista",
        "direccion": "Lateral Autopista México-Puebla 284, San Pablo Xochimehuacan"
    },
    {
        "id": 16,
        "nombre": "Plaza Dorada",
        "categoria": "Centro Comercial",
        "lat": 19.0278,
        "lon": -98.2056,
        "demanda_paquetes": 20,
        "ventana_horaria": "10:30 - 19:30",
        "zona": "Centro",
        "direccion": "Blvd. Héroes del 5 de Mayo 3126, Ladrillera de Benítez, Puebla"
    },
    {
        "id": 17,
        "nombre": "Parque Industrial Chachapa",
        "categoria": "Parque Industrial",
        "lat": 19.0655,
        "lon": -98.0985,
        "demanda_paquetes": 26,
        "ventana_horaria": "08:00 - 17:00",
        "zona": "Oriente",
        "direccion": "Carretera Federal a Tehuacán Km 12.5, Amozoc"
    },
    {
        "id": 18,
        "nombre": "Centro Expositor (Los Fuertes)",
        "categoria": "Recinto de Eventos",
        "lat": 19.0573,
        "lon": -98.1852,
        "demanda_paquetes": 15,
        "ventana_horaria": "09:00 - 18:00",
        "zona": "Centro",
        "direccion": "Ejército de Oriente s/n, Centro Cívico 5 de Mayo, Puebla"
    },
    {
        "id": 19,
        "nombre": "Corredor Vía Atlixcáyotl",
        "categoria": "Zona Corporativa",
        "lat": 19.0152,
        "lon": -98.2450,
        "demanda_paquetes": 22,
        "ventana_horaria": "09:00 - 18:00",
        "zona": "Sur-Poniente",
        "direccion": "Vía Atlixcáyotl 5208, Reserva Territorial Atlixcáyotl"
    },
    {
        "id": 20,
        "nombre": "Plaza San Diego (Forjadores)",
        "categoria": "Centro Comercial",
        "lat": 19.0745,
        "lon": -98.2789,
        "demanda_paquetes": 17,
        "ventana_horaria": "11:00 - 19:00",
        "zona": "Cholula",
        "direccion": "Blvd. Forjadores de Puebla 3401, San Diego Manzanilla"
    },
    {
        "id": 21,
        "nombre": "Complejo Cultural BUAP (CCU)",
        "categoria": "Sector Educativo",
        "lat": 19.0185,
        "lon": -98.2415,
        "demanda_paquetes": 11,
        "ventana_horaria": "09:00 - 17:00",
        "zona": "Sur-Poniente",
        "direccion": "Vía Atlixcáyotl 2299, Corredor Comercial Atlixcáyotl"
    },
    {
        "id": 22,
        "nombre": "Plaza Cristal",
        "categoria": "Centro Comercial",
        "lat": 19.0203,
        "lon": -98.2178,
        "demanda_paquetes": 19,
        "ventana_horaria": "10:30 - 19:30",
        "zona": "Centro",
        "direccion": "Av. San Claudio y Calle 16 de Septiembre, Puebla"
    },
    {
        "id": 23,
        "nombre": "Hospital General del Norte",
        "categoria": "Sector Salud",
        "lat": 19.0915,
        "lon": -98.1762,
        "demanda_paquetes": 9,
        "ventana_horaria": "07:00 - 20:00",
        "zona": "Norte",
        "direccion": "Calle 88 Pte. s/n, Infonavit San Pedro, Puebla"
    },
    {
        "id": 24,
        "nombre": "Parque Industrial Bicentenario",
        "categoria": "Parque Industrial",
        "lat": 19.1021,
        "lon": -98.1524,
        "demanda_paquetes": 23,
        "ventana_horaria": "08:00 - 17:00",
        "zona": "Oriente",
        "direccion": "Carretera a La Resurrección Km 3.5, Puebla"
    }
]


def distancia_haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcula la distancia geodésica entre dos puntos geográficos (en kilómetros)."""
    RADIO_TIERRA_KM = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return RADIO_TIERRA_KM * c


def calcular_matriz_distancias(puntos: List[Dict[str, Any]], factor_tortuosidad: float = 1.25) -> np.ndarray:
    """Calcula la matriz simétrica de distancias viales usando Haversine con factor de tortuosidad."""
    n = len(puntos)
    matriz = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            d = distancia_haversine(
                puntos[i]["lat"], puntos[i]["lon"],
                puntos[j]["lat"], puntos[j]["lon"]
            )
            d_vial = d * factor_tortuosidad
            matriz[i, j] = d_vial
            matriz[j, i] = d_vial
    return matriz


def calcular_matriz_tiempos_realista(puntos: List[Dict[str, Any]], matriz_distancias: np.ndarray) -> np.ndarray:
    """
    Calcula tiempos de traslado realistas considerando si los tramos cruzan el Centro (más lento por semáforos)
    o van por vías rápidas / periférico / autopista.
    """
    n = len(puntos)
    tiempos = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            z1 = puntos[i].get("zona", "Centro")
            z2 = puntos[j].get("zona", "Centro")
            # Si alguno está en Centro o Centro-Norte, velocidad media baja a 24 km/h por semáforos
            if "Centro" in z1 or "Centro" in z2:
                vel = 25.0
            elif "Autopista" in z1 or "Sur-Poniente" in z1:
                vel = 52.0
            else:
                vel = 38.0
            tiempos[i, j] = (matriz_distancias[i, j] / vel) * 60.0
    return tiempos


def consultar_osrm_matriz(puntos: List[Dict[str, Any]], timeout_s: float = 3.0) -> Tuple[np.ndarray, np.ndarray, bool]:
    """
    Consulta el servidor de OpenStreetMap (OSRM) para obtener matriz real asimétrica de calles y sentidos de Puebla.
    Si no hay internet, usa el cálculo local sin fallar.
    """
    dist_fallback = calcular_matriz_distancias(puntos, factor_tortuosidad=1.25)
    tiempo_fallback = calcular_matriz_tiempos_realista(puntos, dist_fallback)

    try:
        coords_str = ";".join(f"{p['lon']:.5f},{p['lat']:.5f}" for p in puntos)
        url = f"https://router.project-osrm.org/table/v1/driving/{coords_str}?annotations=distance,duration"
        resp = requests.get(url, timeout=timeout_s)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == "Ok":
                dist_km = np.array(data["distances"], dtype=float) / 1000.0
                dur_min = np.array(data["durations"], dtype=float) / 60.0
                np.fill_diagonal(dist_km, 0.0)
                np.fill_diagonal(dur_min, 0.0)
                return dist_km, dur_min, True
    except Exception:
        pass

    return dist_fallback, tiempo_fallback, False


CATALOGO_INCIDENCIAS: Dict[str, Dict[str, Any]] = {
    "Manifestación en Centro Histórico (Zócalo / 5 de Mayo)": {
        "clave": "Centro",
        "lat": 19.0437,
        "lon": -98.1983,
        "radio_km": 1.55,
        "desc": "Cierre total del primer cuadro de la ciudad; entregas reubicadas fuera del perímetro y desvío vial activo.",
        "sugerencias": [
            {
                "nombre": "Paseo Bravo / Av. Juárez (13 Sur)",
                "lat": 19.0462,
                "lon": -98.2185,
                "zona": "Centro",
                "direccion": "Av. Juárez y Calle 13 Sur, Paseo Bravo (Fuera del cierre)"
            },
            {
                "nombre": "Diagonal Defensores / Zona Los Fuertes",
                "lat": 19.0635,
                "lon": -98.1970,
                "zona": "Centro-Norte",
                "direccion": "Diagonal Defensores de la República, acceso norte libre"
            },
            {
                "nombre": "Blvd. 5 de Mayo Sur / Zona Dorada",
                "lat": 19.0255,
                "lon": -98.2055,
                "zona": "Centro",
                "direccion": "Blvd. Héroes del 5 de Mayo Sur, fuera del bloqueo"
            },
        ]
    },
    "Accidente en Autopista México-Puebla (Zona FINSA/VW)": {
        "clave": "Autopista",
        "lat": 19.1215,
        "lon": -98.2405,
        "radio_km": 1.10,
        "desc": "Cierre de carriles y accesos en Autopista lateral FINSA; desvío por Periférico / Hermanos Serdán.",
        "sugerencias": [
            {
                "nombre": "Acceso Alterno Cuautlancingo (Periférico)",
                "lat": 19.1045,
                "lon": -98.2625,
                "zona": "Norte-Autopista",
                "direccion": "Anillo Periférico Ecológico Norte, entrada Cuautlancingo"
            },
            {
                "nombre": "Centro Logístico Sanctorum / Forjadores",
                "lat": 19.1135,
                "lon": -98.2660,
                "zona": "Norte-Autopista",
                "direccion": "Corredor Sanctorum, acceso poniente libre"
            },
            {
                "nombre": "Nodo Logístico Blvd. Hermanos Serdán",
                "lat": 19.0935,
                "lon": -98.2265,
                "zona": "Norte",
                "direccion": "Blvd. Hermanos Serdán antes de incorporación a Autopista"
            },
        ]
    },
    "Obras viales en Vía Atlixcáyotl / Angelópolis": {
        "clave": "Sur-Poniente",
        "lat": 19.0325,
        "lon": -98.2325,
        "radio_km": 1.35,
        "desc": "Cierre de gazas y laterales en Vía Atlixcáyotl; reubicación a avenidas periféricas abiertas.",
        "sugerencias": [
            {
                "nombre": "Calzada Zavaleta / Camino Real a Cholula",
                "lat": 19.0465,
                "lon": -98.2520,
                "zona": "Sur-Poniente",
                "direccion": "Calzada Zavaleta, acceso poniente sin obras"
            },
            {
                "nombre": "Av. 31 Poniente / Blvd. Atlixco",
                "lat": 19.0465,
                "lon": -98.2165,
                "zona": "Centro",
                "direccion": "Cruce Blvd. Atlixco y 31 Poniente, circulación abierta"
            },
            {
                "nombre": "Terminal Paseo Destino (Blvd. Las Torres)",
                "lat": 19.0195,
                "lon": -98.2630,
                "zona": "Sur-Poniente",
                "direccion": "Blvd. Municipio Libre 1972, desvío sur libre"
            },
        ]
    }
}


def generar_incidencia_parada_manual(parada_objetivo: Dict[str, Any]) -> Dict[str, Any]:
    """Crea dinámicamente una zona cerrada alrededor de cualquier parada elegida por el usuario y sugiere 3 nodos alternos."""
    lat_c = float(parada_objetivo["lat"])
    lon_c = float(parada_objetivo["lon"])
    radio_km = 1.25
    cos_lat = math.cos(math.radians(lat_c))
    dist_alt = 1.95  # km fuera del cierre

    # Buscar primero puntos reales del catálogo que estén cerca (entre 1.65 km y 4.2 km)
    candidatos_reales = []
    for p in PUNTOS_PUEBLA[1:]:
        d = distancia_haversine(lat_c, lon_c, p["lat"], p["lon"])
        if radio_km * 1.30 <= d <= 4.5:
            candidatos_reales.append((d, p))
    for _, v in LUGARES_RAPIDOS_PUEBLA.items():
        d = distancia_haversine(lat_c, lon_c, v["lat"], v["lon"])
        if radio_km * 1.30 <= d <= 4.5:
            candidatos_reales.append((d, v))
    candidatos_reales.sort(key=lambda x: x[0])

    sugerencias = []
    vistos = set()
    for _, cand in candidatos_reales:
        if cand["nombre"] not in vistos:
            vistos.add(cand["nombre"])
            sugerencias.append({
                "nombre": f"{cand['nombre']} (Punto Cercano Abierto)",
                "lat": cand["lat"],
                "lon": cand["lon"],
                "zona": estimar_zona_puebla(cand["lat"], cand["lon"]),
                "direccion": cand["direccion"]
            })
        if len(sugerencias) >= 2:
            break

    # Completar hasta 3 opciones con puntos cardinales seguros fuera del bloqueo
    offsets = [
        ("Punto Seguro Poniente", 0.004, -dist_alt / (111.32 * cos_lat)),
        ("Punto Seguro Norte", dist_alt / 110.57, 0.003),
        ("Punto Seguro Sur-Oriente", -dist_alt / 110.57, dist_alt / (111.32 * cos_lat) * 0.6),
    ]
    idx_off = 0
    while len(sugerencias) < 3 and idx_off < len(offsets):
        etiqueta, dlat, dlon = offsets[idx_off]
        idx_off += 1
        n_lat = round(lat_c + dlat, 5)
        n_lon = round(lon_c + dlon, 5)
        sugerencias.append({
            "nombre": f"{etiqueta} de {parada_objetivo['nombre'][:18]}",
            "lat": n_lat,
            "lon": n_lon,
            "zona": estimar_zona_puebla(n_lat, n_lon),
            "direccion": f"Perímetro exterior libre ({n_lat:.4f}, {n_lon:.4f})"
        })

    return {
        "clave": "Manual",
        "lat": lat_c,
        "lon": lon_c,
        "radio_km": radio_km,
        "desc": f"Cierre vial directo en los alrededores de {parada_objetivo['nombre']}.",
        "sugerencias": sugerencias
    }


def _distancia_minima_tramo_a_centro_km(
    lon1: float, lat1: float, lon2: float, lat2: float, lon_c: float, lat_c: float
) -> Tuple[float, float, float, float, float]:
    """Devuelve (dist_min_km, ax, ay, bx, by) en plano local (km) centrado en (lon_c, lat_c)."""
    cos_lat = math.cos(math.radians(lat_c))
    ax = (lon1 - lon_c) * 111.32 * cos_lat
    ay = (lat1 - lat_c) * 110.57
    bx = (lon2 - lon_c) * 111.32 * cos_lat
    by = (lat2 - lat_c) * 110.57

    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(ax, ay), ax, ay, bx, by
    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / l2))
    px, py = ax + t * dx, ay + t * dy
    return math.hypot(px, py), ax, ay, bx, by


def insertar_waypoints_rodeo_bloqueo(
    coordenadas: List[List[float]],
    lon_c: float,
    lat_c: float,
    radio_km: float
) -> List[List[float]]:
    """
    Si un tramo entre dos paradas pasa cerca o a través de la zona cerrada,
    inserta puntos guía en las avenidas exteriores para que OSRM rodee el bloqueo.
    """
    if len(coordenadas) < 2:
        return coordenadas

    cos_lat = math.cos(math.radians(lat_c))
    r_deteccion = radio_km * 1.28
    r_rodeo = radio_km * 1.48

    resultado: List[List[float]] = [coordenadas[0]]
    for i in range(len(coordenadas) - 1):
        p1 = coordenadas[i]
        p2 = coordenadas[i + 1]
        d_min, ax, ay, bx, by = _distancia_minima_tramo_a_centro_km(
            p1[0], p1[1], p2[0], p2[1], lon_c, lat_c
        )
        if d_min < r_deteccion:
            ang_a = math.atan2(ay, ax)
            ang_b = math.atan2(by, bx)
            delta = (ang_b - ang_a + math.pi) % (2.0 * math.pi) - math.pi
            # Si cruza casi por el centro exacto, elegir arco consistente
            if abs(delta) > 2.85:
                delta = math.copysign(2.85, delta if delta != 0 else 1.0)

            fracciones = [0.25, 0.50, 0.75] if abs(delta) > 1.6 else [0.35, 0.65]
            for f in fracciones:
                ang_w = ang_a + delta * f
                wx_lon = lon_c + (r_rodeo * math.cos(ang_w)) / (111.32 * cos_lat)
                wy_lat = lat_c + (r_rodeo * math.sin(ang_w)) / 110.57
                resultado.append([round(wx_lon, 5), round(wy_lat, 5)])

        resultado.append(p2)
    return resultado


def _proyectar_fuera_de_circulo(
    polilinea: List[List[float]],
    lon_c: float,
    lat_c: float,
    radio_km: float
) -> List[List[float]]:
    """Garantiza que ningún vértice ni sub-tramo de la polilínea toque el interior del círculo rojo."""
    if len(polilinea) < 2:
        return polilinea

    cos_lat = math.cos(math.radians(lat_c))
    r_borde_seguro = radio_km * 1.07

    # Densificar segmentos largos primero para que el rodeo sea curvo y suave
    densa: List[List[float]] = []
    for i in range(len(polilinea) - 1):
        p1, p2 = polilinea[i], polilinea[i + 1]
        dist_seg = distancia_haversine(p1[1], p1[0], p2[1], p2[0])
        pasos = max(1, int(dist_seg / 0.18))
        for k in range(pasos):
            t = k / pasos
            densa.append([
                (1.0 - t) * p1[0] + t * p2[0],
                (1.0 - t) * p1[1] + t * p2[1]
            ])
    densa.append(polilinea[-1])

    ajustada: List[List[float]] = []
    for lon, lat in densa:
        x = (lon - lon_c) * 111.32 * cos_lat
        y = (lat - lat_c) * 110.57
        r = math.hypot(x, y)
        if r < r_borde_seguro:
            ux, uy = (x / r, y / r) if r > 1e-6 else (1.0, 0.0)
            lon = lon_c + (ux * r_borde_seguro) / (111.32 * cos_lat)
            lat = lat_c + (uy * r_borde_seguro) / 110.57
        ajustada.append([float(lon), float(lat)])

    return ajustada


def obtener_trazado_calles_osrm(
    coordenadas: List[List[float]],
    timeout_s: float = 3.0,
    bloqueo_info: Optional[Dict[str, Any]] = None
) -> List[List[float]]:
    """
    Devuelve la geometría exacta doblando por las calles reales de Puebla usando OSRM.
    Si hay una zona cerrada activa (bloqueo_info), inserta puntos de rodeo vial para no cruzar el bloqueo.
    """
    if len(coordenadas) < 2:
        return coordenadas

    coords_consulta = coordenadas
    if bloqueo_info is not None:
        coords_consulta = insertar_waypoints_rodeo_bloqueo(
            coordenadas,
            bloqueo_info["lon"],
            bloqueo_info["lat"],
            bloqueo_info["radio_km"]
        )

    trazado = None
    try:
        coords_str = ";".join(f"{c[0]:.5f},{c[1]:.5f}" for c in coords_consulta)
        url = f"https://router.project-osrm.org/route/v1/driving/{coords_str}?overview=full&geometries=geojson"
        resp = requests.get(url, timeout=timeout_s)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == "Ok" and data.get("routes"):
                trazado = data["routes"][0]["geometry"]["coordinates"]
    except Exception:
        trazado = None

    if trazado is None:
        trazado = interpolar_recorrido(coords_consulta, num_muestras_tramo=12)

    if bloqueo_info is not None:
        trazado = _proyectar_fuera_de_circulo(
            trazado,
            bloqueo_info["lon"],
            bloqueo_info["lat"],
            bloqueo_info["radio_km"]
        )

    return trazado


def interpolar_recorrido(
    coordenadas: List[List[float]],
    num_muestras_tramo: int = 12,
    bloqueo_info: Optional[Dict[str, Any]] = None
) -> List[List[float]]:
    """Genera puntos intermedios uniformes y respeta rodeos si existe un bloqueo activo."""
    if len(coordenadas) < 2:
        return coordenadas

    coords_base = coordenadas
    if bloqueo_info is not None:
        coords_base = insertar_waypoints_rodeo_bloqueo(
            coordenadas,
            bloqueo_info["lon"],
            bloqueo_info["lat"],
            bloqueo_info["radio_km"]
        )

    recorrido_completo = []
    for i in range(len(coords_base) - 1):
        p1 = coords_base[i]
        p2 = coords_base[i + 1]
        for t in np.linspace(0, 1, num_muestras_tramo, endpoint=False):
            lon = (1.0 - t) * p1[0] + t * p2[0]
            lat = (1.0 - t) * p1[1] + t * p2[1]
            recorrido_completo.append([float(lon), float(lat)])
    recorrido_completo.append([float(coords_base[-1][0]), float(coords_base[-1][1])])

    if bloqueo_info is not None:
        recorrido_completo = _proyectar_fuera_de_circulo(
            recorrido_completo,
            bloqueo_info["lon"],
            bloqueo_info["lat"],
            bloqueo_info["radio_km"]
        )
    return recorrido_completo


def reubicar_paradas_en_zona_cerrada(
    puntos_originales: List[Dict[str, Any]],
    info_incidente: Optional[Dict[str, Any]],
    indice_sugerencia: int = 0,
    omitir_bloqueadas: bool = False
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Detecta qué paradas caen dentro del círculo rojo cerrado:
    - Si omitir_bloqueadas=False: las mueve automáticamente al Destino Alterno Sugerido elegido.
    - Si omitir_bloqueadas=True: pospone esas paradas para no entrar a la zona cerrada.
    Devuelve: (puntos_operativos_reindexados, registros_de_cambios)
    """
    if info_incidente is None:
        return [dict(p) for p in puntos_originales], []

    lat_c = info_incidente["lat"]
    lon_c = info_incidente["lon"]
    radio_km = info_incidente["radio_km"]
    sugerencias = info_incidente.get("sugerencias", [])
    sug_base = sugerencias[min(indice_sugerencia, len(sugerencias) - 1)] if sugerencias else None

    operativos: List[Dict[str, Any]] = []
    cambios: List[Dict[str, Any]] = []
    contador_reubicados = 0

    for idx, p in enumerate(puntos_originales):
        if idx == 0:
            # El Hub UTP nunca se borra
            copia_hub = dict(p)
            copia_hub["id"] = 0
            operativos.append(copia_hub)
            continue

        dist_al_cierre = distancia_haversine(lat_c, lon_c, p["lat"], p["lon"])
        if dist_al_cierre <= radio_km * 1.03:
            if omitir_bloqueadas and len(puntos_originales) - len(cambios) > 3:
                cambios.append({
                    "original_nombre": p["nombre"],
                    "original_lat": p["lat"],
                    "original_lon": p["lon"],
                    "accion": "omitido",
                    "nuevo_nombre": "Entrega pospuesta (zona cerrada)",
                    "nuevo_lat": None,
                    "nuevo_lon": None,
                    "demanda_paquetes": p.get("demanda_paquetes", 0)
                })
                continue

            if sug_base is not None:
                # Pequeño desfase si hubiera más de 1 cliente reubicado al mismo punto seguro
                offset_lat = 0.0014 * contador_reubicados
                offset_lon = -0.0014 * contador_reubicados
                contador_reubicados += 1

                n_lat = round(sug_base["lat"] + offset_lat, 5)
                n_lon = round(sug_base["lon"] + offset_lon, 5)
                nombre_corto_orig = p["nombre"].split("(")[0].strip()
                nuevo_nombre = f"🔀 {sug_base['nombre']} (Alterno a {nombre_corto_orig})"

                nodo_alt = dict(p)
                nodo_alt.update({
                    "id": len(operativos),
                    "nombre": nuevo_nombre,
                    "categoria": f"Destino Alterno Sugerido (Cerrado: {nombre_corto_orig})",
                    "lat": n_lat,
                    "lon": n_lon,
                    "zona": sug_base.get("zona", estimar_zona_puebla(n_lat, n_lon)),
                    "direccion": sug_base["direccion"],
                    "es_alterno": True,
                    "origen_bloqueado": p["nombre"]
                })
                operativos.append(nodo_alt)
                cambios.append({
                    "original_nombre": p["nombre"],
                    "original_lat": p["lat"],
                    "original_lon": p["lon"],
                    "accion": "reubicado",
                    "nuevo_nombre": sug_base["nombre"],
                    "nuevo_lat": n_lat,
                    "nuevo_lon": n_lon,
                    "demanda_paquetes": p.get("demanda_paquetes", 0)
                })
                continue

        copia = dict(p)
        copia["id"] = len(operativos)
        operativos.append(copia)

    return operativos, cambios


def aplicar_penalizacion_rodeo_matriz(
    puntos: List[Dict[str, Any]],
    matriz_dist: np.ndarray,
    matriz_tiempo: np.ndarray,
    info_incidente: Optional[Dict[str, Any]]
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Si el tramo entre dos paradas activas tendría que cruzar la zona cerrada,
    suma en la matriz la distancia y minutos reales de rodear el perímetro bloqueado.
    """
    d_mod = matriz_dist.copy()
    t_mod = matriz_tiempo.copy()
    if info_incidente is None:
        return d_mod, t_mod

    lat_c = info_incidente["lat"]
    lon_c = info_incidente["lon"]
    radio_km = info_incidente["radio_km"]
    n = len(puntos)

    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            d_min, _, _, _, _ = _distancia_minima_tramo_a_centro_km(
                puntos[i]["lon"], puntos[i]["lat"],
                puntos[j]["lon"], puntos[j]["lat"],
                lon_c, lat_c
            )
            if d_min < radio_km * 1.15:
                # Costo adicional por rodear el perímetro cerrado
                km_extra = (radio_km - d_min) * 2.2 + 1.4
                d_mod[i, j] += km_extra
                t_mod[i, j] += (km_extra / 28.0) * 60.0 + 4.0

    return d_mod, t_mod


def generar_enlace_google_maps(puntos_ruta: List[Dict[str, Any]]) -> str:
    """Genera un enlace directo para abrir el recorrido completo con paradas en Google Maps."""
    if not puntos_ruta:
        return "https://www.google.com/maps"

    origen = f"{puntos_ruta[0]['lat']},{puntos_ruta[0]['lon']}"
    destino = f"{puntos_ruta[-1]['lat']},{puntos_ruta[-1]['lon']}"

    if len(puntos_ruta) > 2:
        intermedios = puntos_ruta[1:-1][:9]
        waypoints = "|".join(f"{p['lat']},{p['lon']}" for p in intermedios)
        url = (
            f"https://www.google.com/maps/dir/?api=1&origin={origen}&destination={destino}"
            f"&waypoints={urllib.parse.quote(waypoints)}&travelmode=driving"
        )
    else:
        url = f"https://www.google.com/maps/dir/?api=1&origin={origen}&destination={destino}&travelmode=driving"

    return url


def generar_imagen_qr_bytes(texto_url: str) -> Optional[bytes]:
    """Genera el código QR 100% en local (sin internet) y devuelve los bytes PNG para Streamlit."""
    if not HAY_QRCODE:
        return None
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=7,
        border=2,
    )
    qr.add_data(texto_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generar_gpx_ruta(puntos_ruta: List[Dict[str, Any]], nombre_ruta: str = "OptiRoute AI Puebla") -> str:
    """Genera un archivo GPX estándar compatible con GPS Garmin, teléfonos móviles y apps de navegación."""
    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" creator="OptiRoute AI - UTP Puebla" xmlns="http://www.topografix.com/GPX/1/1">',
        f'  <metadata><name>{nombre_ruta}</name><desc>Ruta optimizada de despacho logistico</desc></metadata>'
    ]
    for paso, p in enumerate(puntos_ruta):
        xml_lines.append(
            f'  <wpt lat="{p["lat"]:.6f}" lon="{p["lon"]:.6f}">'
            f'<name>Parada #{paso}: {p["nombre"]}</name>'
            f'<desc>{p.get("categoria", "")} - Demanda: {p.get("demanda_paquetes", 0)} paq.</desc></wpt>'
        )
    xml_lines.append('  <rte>')
    xml_lines.append(f'    <name>{nombre_ruta}</name>')
    for p in puntos_ruta:
        xml_lines.append(f'    <rtept lat="{p["lat"]:.6f}" lon="{p["lon"]:.6f}"><name>{p["nombre"]}</name></rtept>')
    xml_lines.append('  </rte>')
    xml_lines.append('</gpx>')
    return "\n".join(xml_lines)


def obtener_subconjunto_puntos(n_puntos: int) -> List[Dict[str, Any]]:
    total = len(PUNTOS_PUEBLA)
    n = max(4, min(n_puntos, total))
    return [dict(p) for p in PUNTOS_PUEBLA[:n]]


def estimar_zona_puebla(lat: float, lon: float) -> str:
    """Clasifica automáticamente en qué zona de Puebla cae una coordenada."""
    if lon < -98.270:
        return "Cholula"
    if lat > 19.095 and lon < -98.175:
        return "Norte-Autopista"
    if lat < 19.035 and lon < -98.220:
        return "Sur-Poniente"
    if lon > -98.165:
        return "Oriente"
    if lat > 19.070:
        return "Norte"
    return "Centro"


# Catálogo extra de lugares frecuentes de Puebla por si no hay internet al buscar
LUGARES_RAPIDOS_PUEBLA: Dict[str, Dict[str, Any]] = {
    "estadio cuauhtemoc": {"nombre": "Estadio Cuauhtémoc", "lat": 19.0778, "lon": -98.1644, "direccion": "Calz. Ignacio Zaragoza 666, Parque Industrial Puebla 2000"},
    "auditorio metropolitano": {"nombre": "Auditorio Metropolitano Puebla", "lat": 19.0338, "lon": -98.2371, "direccion": "Calle Sirio s/n, Reserva Territorial Atlixcáyotl"},
    "paseo destino": {"nombre": "Terminal Paseo Destino", "lat": 19.0195, "lon": -98.2630, "direccion": "Blvd. Municipio Libre 1972, Las Torres, Puebla"},
    "explanada puebla": {"nombre": "Centro Comercial Explanada Puebla", "lat": 19.0419, "lon": -98.2923, "direccion": "Calle Ignacio Allende 512, Santiago Momoxpan"},
    "parque puebla": {"nombre": "Centro Comercial Parque Puebla", "lat": 19.0725, "lon": -98.1722, "direccion": "Calz. Ignacio Zaragoza 410, Corredor Industrial La Ciénega"},
    "ciudad universitaria buap": {"nombre": "Ciudad Universitaria BUAP (CU)", "lat": 18.9995, "lon": -98.2005, "direccion": "Av. San Claudio s/n, Jardines de San Manuel, Puebla"},
    "upaep": {"nombre": "UPAEP Campus Central", "lat": 19.0485, "lon": -98.2162, "direccion": "Calle 21 Sur 1103, Barrio de Santiago, Puebla"},
    "udlap": {"nombre": "UDLAP (San Andrés Cholula)", "lat": 19.0544, "lon": -98.2833, "direccion": "Ex Hacienda Sta. Catarina Mártir, San Andrés Cholula"},
    "aeropuerto hermanos serdan": {"nombre": "Aeropuerto Internacional de Puebla (Huejotzingo)", "lat": 19.1581, "lon": -98.3714, "direccion": "Carretera Federal México-Puebla Km 91.5, Huejotzingo"},
    "valsequillo": {"nombre": "Zona Valsequillo / Africam Safari", "lat": 18.9365, "lon": -98.1368, "direccion": "Blvd. Capitán Carlos Camacho Espíritu Km 16.5, Puebla"},
    "amozoc": {"nombre": "Centro de Amozoc de Mota", "lat": 19.0450, "lon": -98.0442, "direccion": "Zócalo de Amozoc, Carretera Federal Puebla-Tehuacán"},
    "cuautlancingo": {"nombre": "Centro de Cuautlancingo", "lat": 19.0911, "lon": -98.2736, "direccion": "Av. México-Puebla, San Juan Cuautlancingo"},
    "atlixco": {"nombre": "Centro de Atlixco", "lat": 18.9088, "lon": -98.4321, "direccion": "Plaza de Armas, Centro, Atlixco, Puebla"},
    "mercado hidalgo": {"nombre": "Mercado Hidalgo Puebla", "lat": 19.0760, "lon": -98.1982, "direccion": "Blvd. Norte 1802, La Loma, Puebla"},
    "loreto": {"nombre": "Plaza Loreto Puebla", "lat": 19.0601, "lon": -98.1795, "direccion": "Calz. Ignacio Zaragoza 266, Los Fuertes, Puebla"},
    "sonata": {"nombre": "Distrito Sonata (Lomas de Angelópolis)", "lat": 18.9921, "lon": -98.2785, "direccion": "Paseo Opera, Lomas de Angelópolis, San Andrés Cholula"},
}


def buscar_destino_en_puebla(consulta: str, timeout_s: float = 3.5) -> Optional[Dict[str, Any]]:
    """
    Busca cualquier lugar, colonia, empresa o dirección en Puebla y devuelve sus coordenadas reales.
    1) Revisa catálogo rápido local y los 25 nodos base.
    2) Consulta Nominatim (OpenStreetMap) acotado a Puebla para encontrar cualquier lugar real escrito por el usuario.
    """
    texto = consulta.strip()
    if not texto:
        return None

    clave = (
        texto.lower()
        .replace("á", "a").replace("é", "e").replace("í", "i")
        .replace("ó", "o").replace("ú", "u")
    )

    # 1. Revisar catálogo rápido offline
    for k, info in LUGARES_RAPIDOS_PUEBLA.items():
        if k in clave or clave in k:
            return {
                "nombre": info["nombre"],
                "lat": info["lat"],
                "lon": info["lon"],
                "direccion": info["direccion"],
                "zona": estimar_zona_puebla(info["lat"], info["lon"])
            }

    # 2. Revisar catálogo de 25 puntos base
    for p in PUNTOS_PUEBLA:
        nom_norm = (
            p["nombre"].lower()
            .replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u")
        )
        if clave in nom_norm:
            return {
                "nombre": p["nombre"],
                "lat": p["lat"],
                "lon": p["lon"],
                "direccion": p["direccion"],
                "zona": p.get("zona", estimar_zona_puebla(p["lat"], p["lon"]))
            }

    # 3. Geocodificación en vivo con OpenStreetMap (Nominatim) enfocada en Puebla
    try:
        query_osm = texto if "puebla" in clave else f"{texto}, Puebla, Mexico"
        url = (
            "https://nominatim.openstreetmap.org/search?"
            f"q={urllib.parse.quote(query_osm)}&format=json&limit=1"
            "&viewbox=-98.55,19.25,-97.90,18.85&bounded=0"
        )
        headers = {"User-Agent": "OptiRouteAI-UTP-Puebla/2.0"}
        resp = requests.get(url, headers=headers, timeout=timeout_s)
        if resp.status_code == 200:
            resultados = resp.json()
            if resultados:
                r0 = resultados[0]
                lat_enc = round(float(r0["lat"]), 5)
                lon_enc = round(float(r0["lon"]), 5)
                partes_dir = r0.get("display_name", texto).split(",")
                nombre_corto = partes_dir[0].strip() if partes_dir else texto
                dir_resumen = ", ".join(p.strip() for p in partes_dir[:3])
                return {
                    "nombre": nombre_corto if len(nombre_corto) > 3 else texto.title(),
                    "lat": lat_enc,
                    "lon": lon_enc,
                    "direccion": dir_resumen,
                    "zona": estimar_zona_puebla(lat_enc, lon_enc)
                }
    except Exception:
        pass

    return None


def generar_puntos_sinteticos(n_puntos: int, centro_lat: float = 19.0583, centro_lon: float = -98.1517) -> List[Dict[str, Any]]:
    np.random.seed(42)
    zonas_posibles = ["Norte", "Centro", "Sur-Poniente", "Oriente", "Cholula"]
    puntos = [
        {
            "id": 0,
            "nombre": "UTP - Almacén Central (Hub)",
            "categoria": "Hub Central",
            "lat": centro_lat,
            "lon": centro_lon,
            "demanda_paquetes": 0,
            "ventana_horaria": "06:00 - 20:00",
            "zona": "Oriente",
            "direccion": "Antiguo Camino a La Resurrección 1002-A, Puebla"
        }
    ]
    for i in range(1, n_puntos):
        lat = centro_lat + float(np.random.uniform(-0.075, 0.075))
        lon = centro_lon + float(np.random.uniform(-0.14, 0.14))
        puntos.append({
            "id": i,
            "nombre": f"Cliente #{i:02d}",
            "categoria": "Punto de Entrega",
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "demanda_paquetes": int(np.random.randint(8, 36)),
            "ventana_horaria": "09:00 - 18:00",
            "zona": zonas_posibles[i % len(zonas_posibles)],
            "direccion": f"Zona Metropolitana Puebla #{i}"
        })
    return puntos
