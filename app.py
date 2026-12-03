import io
import time
import pandas as pd
import numpy as np
import pydeck as pdk
import streamlit as st

import algorithms
import puebla_data

# Colores distintivos por camioneta para el mapa y tarjetas
COLORES_FLOTA_RGBA = [
    [16, 185, 129, 240],   # Camioneta 1: Verde Esmeralda
    [37, 99, 235, 240],    # Camioneta 2: Azul Real
    [245, 158, 11, 240],   # Camioneta 3: Naranja Ámbar
    [168, 85, 247, 240],   # Camioneta 4: Morado
]
COLORES_FLOTA_HEX = ["#10B981", "#2563EB", "#F59E0B", "#A855F7"]
NOMBRES_COLORES = ["Verde", "Azul", "Naranja", "Morada"]


@st.cache_data(show_spinner=False, ttl=600)
def obtener_matrices_puebla_cached(puntos_json_key: str, puntos: list, usar_calles_reales: bool):
    if usar_calles_reales:
        return puebla_data.consultar_osrm_matriz(puntos, timeout_s=3.0)
    dist = puebla_data.calcular_matriz_distancias(puntos, factor_tortuosidad=1.25)
    tiempos = puebla_data.calcular_matriz_tiempos_realista(puntos, dist)
    return dist, tiempos, False


@st.cache_data(show_spinner=False, ttl=600)
def obtener_polilinea_cached(coords_tuple: tuple, usar_calles_reales: bool, bloqueo_tuple: tuple = None):
    coords_lista = [list(c) for c in coords_tuple]
    bloqueo_dict = None
    if bloqueo_tuple is not None:
        bloqueo_dict = {"lon": bloqueo_tuple[0], "lat": bloqueo_tuple[1], "radio_km": bloqueo_tuple[2]}
    if usar_calles_reales:
        return puebla_data.obtener_trazado_calles_osrm(coords_lista, timeout_s=3.0, bloqueo_info=bloqueo_dict)
    return puebla_data.interpolar_recorrido(coords_lista, num_muestras_tramo=12, bloqueo_info=bloqueo_dict)


def _capas_incidente_y_desvios(incidente_info, cambios_incidente):
    """Dibuja el perímetro cerrado, marca con X el nodo inaccesible y traza un arco hacia el nuevo nodo alterno."""
    capas_extra = []
    if incidente_info is None:
        return capas_extra

    radio_metros = int(incidente_info.get("radio_km", 1.5) * 1000)
    df_inc = pd.DataFrame([{
        "lon": incidente_info["lon"],
        "lat": incidente_info["lat"],
        "nombre": "🚫 ZONA CERRADA AL PASO",
        "categoria": "Perímetro bloqueado — Rutas desviadas",
        "demanda_paquetes": 0,
        "ventana_horaria": "Cerrado",
        "direccion": incidente_info["desc"]
    }])
    capas_extra.append(pdk.Layer(
        "ScatterplotLayer",
        data=df_inc,
        get_position=["lon", "lat"],
        get_color=[239, 68, 68, 65],
        stroked=True,
        get_line_color=[220, 38, 38, 240],
        line_width_min_pixels=3,
        get_radius=radio_metros,
        pickable=True,
    ))

    if cambios_incidente:
        cerrados_rows = []
        arcos_rows = []
        anillos_alt_rows = []
        for c in cambios_incidente:
            cerrados_rows.append({
                "lon": c["original_lon"],
                "lat": c["original_lat"],
                "nombre": f"🚫 CERRADO: {c['original_nombre']}",
                "categoria": f"Reubicado a: {c['nuevo_nombre']}",
                "demanda_paquetes": c["demanda_paquetes"],
                "ventana_horaria": "Inaccesible",
                "direccion": "Punto dentro de zona bloqueada",
                "etiqueta": "X"
            })
            if c["accion"] == "reubicado" and c["nuevo_lon"] is not None:
                arcos_rows.append({
                    "from_lon": c["original_lon"],
                    "from_lat": c["original_lat"],
                    "to_lon": c["nuevo_lon"],
                    "to_lat": c["nuevo_lat"],
                    "nombre": f"🔀 Reubicación: {c['original_nombre']} → {c['nuevo_nombre']}",
                    "categoria": "Cambio automático a destino seguro",
                    "demanda_paquetes": c["demanda_paquetes"],
                    "ventana_horaria": "Activo",
                    "direccion": "Fuera del perímetro cerrado"
                })
                anillos_alt_rows.append({
                    "lon": c["nuevo_lon"],
                    "lat": c["nuevo_lat"]
                })

        if cerrados_rows:
            df_cerr = pd.DataFrame(cerrados_rows)
            capas_extra.append(pdk.Layer(
                "ScatterplotLayer",
                data=df_cerr,
                get_position=["lon", "lat"],
                get_color=[153, 27, 27, 235],
                stroked=True,
                get_line_color=[255, 255, 255, 240],
                line_width_min_pixels=2,
                get_radius=300,
                pickable=True,
            ))
            capas_extra.append(pdk.Layer(
                "TextLayer",
                data=df_cerr,
                get_position=["lon", "lat"],
                get_text="etiqueta",
                get_color=[255, 255, 255, 255],
                get_size=14,
                get_alignment_baseline="'center'",
                get_text_anchor="'middle'",
            ))

        if anillos_alt_rows:
            capas_extra.append(pdk.Layer(
                "ScatterplotLayer",
                data=pd.DataFrame(anillos_alt_rows),
                get_position=["lon", "lat"],
                filled=False,
                stroked=True,
                get_line_color=[6, 182, 212, 255],
                line_width_min_pixels=4,
                get_radius=470,
            ))

        if arcos_rows:
            capas_extra.append(pdk.Layer(
                "ArcLayer",
                data=pd.DataFrame(arcos_rows),
                get_source_position=["from_lon", "from_lat"],
                get_target_position=["to_lon", "to_lat"],
                get_source_color=[239, 68, 68, 230],
                get_target_color=[6, 182, 212, 255],
                get_width=4,
                pickable=True,
            ))

    return capas_extra


def construir_capas_mapa_unico(df_puntos, camino_rec, camino_pend, vehiculo_df, halo_df, incidente_info, cambios_incidente=None):
    capas = _capas_incidente_y_desvios(incidente_info, cambios_incidente)

    if camino_pend is not None and len(camino_pend) > 1:
        capas.append(pdk.Layer(
            "PathLayer",
            data=pd.DataFrame([{"nombre": "Tramo por recorrer", "categoria": "Ruta Óptima", "direccion": "", "camino": camino_pend}]),
            get_path="camino",
            get_color=[37, 99, 235, 195] if camino_rec is None else [148, 163, 184, 175],
            width_scale=18,
            width_min_pixels=4,
            cap_rounded=True,
            joint_rounded=True,
        ))

    if camino_rec is not None and len(camino_rec) > 1:
        capas.append(pdk.Layer(
            "PathLayer",
            data=pd.DataFrame([{"nombre": "Tramo completado", "categoria": "Ruta Entregada", "direccion": "", "camino": camino_rec}]),
            get_path="camino",
            get_color=[16, 185, 129, 245],
            width_scale=22,
            width_min_pixels=6,
            cap_rounded=True,
            joint_rounded=True,
        ))

    capas.append(pdk.Layer(
        "ScatterplotLayer",
        data=df_puntos,
        get_position=["lon", "lat"],
        get_color="color",
        get_radius="radio",
        stroked=True,
        get_line_color=[255, 255, 255, 230],
        line_width_min_pixels=2,
        pickable=True,
        auto_highlight=True,
    ))

    capas.append(pdk.Layer(
        "TextLayer",
        data=df_puntos,
        get_position=["lon", "lat"],
        get_text="etiqueta_mapa",
        get_color=[255, 255, 255, 255],
        get_size=13,
        get_alignment_baseline="'center'",
        get_text_anchor="'middle'",
    ))

    if halo_df is not None:
        capas.append(pdk.Layer(
            "ScatterplotLayer",
            data=halo_df,
            get_position=["lon", "lat"],
            get_color=[251, 191, 36, 95],
            get_radius="radio",
        ))

    if vehiculo_df is not None:
        capas.append(pdk.Layer(
            "ScatterplotLayer",
            data=vehiculo_df,
            get_position=["lon", "lat"],
            get_color=[245, 158, 11, 255],
            get_radius="radio",
            stroked=True,
            get_line_color=[255, 255, 255, 255],
            line_width_min_pixels=2,
        ))

    return capas


def construir_capas_mapa_flotilla(df_puntos, polilineas_flota, incidente_info, cambios_incidente=None):
    capas = _capas_incidente_y_desvios(incidente_info, cambios_incidente)

    if polilineas_flota:
        capas.append(pdk.Layer(
            "PathLayer",
            data=pd.DataFrame(polilineas_flota),
            get_path="camino",
            get_color="color",
            width_scale=20,
            width_min_pixels=5,
            cap_rounded=True,
            joint_rounded=True,
            pickable=True,
        ))

    capas.append(pdk.Layer(
        "ScatterplotLayer",
        data=df_puntos,
        get_position=["lon", "lat"],
        get_color="color",
        get_radius="radio",
        stroked=True,
        get_line_color=[255, 255, 255, 235],
        line_width_min_pixels=2,
        pickable=True,
        auto_highlight=True,
    ))

    capas.append(pdk.Layer(
        "TextLayer",
        data=df_puntos,
        get_position=["lon", "lat"],
        get_text="etiqueta_mapa",
        get_color=[255, 255, 255, 255],
        get_size=13,
        get_alignment_baseline="'center'",
        get_text_anchor="'middle'",
    ))

    return capas


# ================= CONFIGURACIÓN DE PÁGINA Y ESTILOS =================
st.set_page_config(
    page_title="OptiRoute AI · Logística Puebla",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .hero-box {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
        color: white;
        padding: 1.35rem 1.75rem;
        border-radius: 14px;
        margin-bottom: 1.1rem;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.12);
    }
    .hero-title {
        font-size: 1.85rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        margin: 0 0 0.25rem 0;
    }
    .hero-sub {
        font-size: 0.98rem;
        color: #CBD5E1;
        margin: 0 0 0.75rem 0;
    }
    .chip {
        display: inline-block;
        padding: 4px 11px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        margin-right: 6px;
        background: rgba(255, 255, 255, 0.14);
        color: #F8FAFC;
        border: 1px solid rgba(255, 255, 255, 0.22);
    }
    .truck-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.03);
        height: 100%;
    }
    .qr-box {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 14px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)


def reindexar_paradas(lista_puntos: list) -> list:
    """Garantiza que el índice 'id' sea consecutivo 0..N-1 (con 0 siempre como Hub UTP)."""
    limpia = []
    for nuevo_id, p in enumerate(lista_puntos):
        copia = dict(p)
        copia["id"] = nuevo_id
        if nuevo_id == 0:
            copia["demanda_paquetes"] = 0
        limpia.append(copia)
    return limpia


# ================= ESTADO PERSISTENTE DE PARADAS EDITABLES =================
if "paradas_activas" not in st.session_state:
    st.session_state.paradas_activas = reindexar_paradas(puebla_data.obtener_subconjunto_puntos(10))
if "plantilla_previa" not in st.session_state:
    st.session_state.plantilla_previa = ("Zona Metropolitana de Puebla (Editable)", 10)


# ================= BARRA LATERAL SIMPLE E INTUITIVA =================
with st.sidebar:
    st.markdown("## 🚚 Panel de Control")
    st.caption("Personaliza destinos, elimina paradas o agrega nuevos puntos y la IA recalcula al instante.")

    fuente_datos = st.selectbox(
        "📍 Base de paradas:",
        [
            "Zona Metropolitana de Puebla (Editable)",
            "Clientes al azar en Puebla (Prueba libre)",
            "Subir archivo propio (.CSV)"
        ]
    )

    if "Zona Metropolitana" in fuente_datos:
        num_base = st.slider(
            "Cargar plantilla inicial (nodos):",
            min_value=5,
            max_value=len(puebla_data.PUNTOS_PUEBLA),
            value=10,
            help="Carga una base de paradas que luego puedes editar, borrar o cambiar una por una en la pestaña 'Editar Destinos'."
        )
        clave_plantilla = (fuente_datos, num_base)
        if st.session_state.plantilla_previa != clave_plantilla:
            st.session_state.paradas_activas = reindexar_paradas(puebla_data.obtener_subconjunto_puntos(num_base))
            st.session_state.plantilla_previa = clave_plantilla
    elif "azar" in fuente_datos:
        num_base = st.slider("Cantidad de paradas al azar:", min_value=6, max_value=25, value=12)
        clave_plantilla = (fuente_datos, num_base)
        if st.session_state.plantilla_previa != clave_plantilla:
            st.session_state.paradas_activas = reindexar_paradas(puebla_data.generar_puntos_sinteticos(num_base))
            st.session_state.plantilla_previa = clave_plantilla
    else:
        archivo_csv = st.file_uploader("Cargar CSV (nombre, lat, lon, demanda_paquetes):", type=["csv"])
        if archivo_csv is not None:
            clave_plantilla = ("csv", archivo_csv.name, archivo_csv.size)
            if st.session_state.plantilla_previa != clave_plantilla:
                df_sub = pd.read_csv(archivo_csv)
                cargados = df_sub.to_dict(orient="records")
                for idx_p, p_row in enumerate(cargados):
                    p_row.setdefault("categoria", "Cliente CSV")
                    p_row.setdefault("demanda_paquetes", 15)
                    p_row.setdefault("ventana_horaria", "09:00 - 18:00")
                    p_row.setdefault("direccion", "Puebla")
                    p_row.setdefault("zona", puebla_data.estimar_zona_puebla(float(p_row["lat"]), float(p_row["lon"])))
                st.session_state.paradas_activas = reindexar_paradas(cargados)
                st.session_state.plantilla_previa = clave_plantilla

    if st.button("🔄 Restaurar lista original", use_container_width=True):
        n_rest = st.session_state.plantilla_previa[1] if isinstance(st.session_state.plantilla_previa[1], int) else 10
        if "azar" in fuente_datos:
            st.session_state.paradas_activas = reindexar_paradas(puebla_data.generar_puntos_sinteticos(n_rest))
        else:
            st.session_state.paradas_activas = reindexar_paradas(puebla_data.obtener_subconjunto_puntos(n_rest))
        st.rerun()

    puntos_base = st.session_state.paradas_activas
    num_puntos = len(puntos_base)
    total_paq_sidebar = sum(p.get("demanda_paquetes", 0) for p in puntos_base)
    st.info(f"📌 **{num_puntos - 1} destinos activos** (+ Hub UTP) · **{total_paq_sidebar} paq**")

    with st.expander("✏️ Edición Rápida (Quitar / Agregar)", expanded=False):
        if len(puntos_base) > 3:
            nombres_quitar = [f"{p['nombre']}" for p in puntos_base[1:]]
            quitar_rapido = st.selectbox("Quitar parada:", nombres_quitar, key="sb_quitar_rapido")
            if st.button("🗑️ Eliminar parada", use_container_width=True, key="btn_sb_quitar"):
                idx_q = nombres_quitar.index(quitar_rapido) + 1
                st.session_state.paradas_activas = reindexar_paradas(
                    [p for i, p in enumerate(puntos_base) if i != idx_q]
                )
                st.rerun()
        nuevo_rapido = st.text_input("Agregar destino en Puebla:", placeholder="Ej. Sonata, UPAEP, Loreto...", key="sb_nuevo_txt")
        if st.button("➕ Agregar destino", use_container_width=True, key="btn_sb_agregar"):
            res_b = puebla_data.buscar_destino_en_puebla(nuevo_rapido)
            if res_b:
                st.session_state.paradas_activas = reindexar_paradas(puntos_base + [{
                    "id": len(puntos_base),
                    "nombre": res_b["nombre"],
                    "categoria": "Nuevo Cliente",
                    "lat": res_b["lat"],
                    "lon": res_b["lon"],
                    "demanda_paquetes": 18,
                    "ventana_horaria": "09:00 - 18:00",
                    "zona": res_b["zona"],
                    "direccion": res_b["direccion"]
                }])
                st.rerun()
            else:
                st.warning("Escribe un lugar conocido de Puebla.")

    st.markdown("---")
    st.markdown("### 🚛 1. Modo de Reparto")
    modo_flota = st.radio(
        "¿Cómo quieres repartir los pedidos?",
        [
            "Flotilla con límite de carga (Varias camionetas)",
            "Una sola camioneta (Circuito único)"
        ],
        index=0
    )

    es_cvrp = "Flotilla" in modo_flota
    if es_cvrp:
        num_vehiculos = st.slider("Camionetas disponibles:", min_value=2, max_value=4, value=3)
        cap_sugerida = max(60, int(np.ceil((total_paq_sidebar / num_vehiculos) / 10.0) * 10) + 10)
        capacidad_vehiculo = st.slider(
            "Capacidad por camioneta (paquetes):",
            min_value=50,
            max_value=200,
            value=min(200, cap_sugerida),
            step=10,
            help=f"Hay {total_paq_sidebar} paquetes en total para repartir."
        )
    else:
        num_vehiculos = 1
        capacidad_vehiculo = 9999

    st.markdown("---")
    st.markdown("### 🧠 2. Inteligencia y Prioridad")

    prioridad_usuario = st.radio(
        "¿Qué te importa más hoy?",
        [
            "Equilibrado (Distancia + Tiempo)",
            "Ahorrar kilómetros (Ruta más corta)",
            "Llegar más rápido (Evitar tráfico)"
        ],
        index=0
    )

    usar_turbo_memetico = st.toggle(
        "⚡ Modo Turbo Memético (Genético + 2-Opt)",
        value=True,
        help="Combina el Algoritmo Genético con búsqueda local 2-Opt para desenredar cruces de calles automáticamente."
    )

    usar_calles_reales = st.toggle(
        "🛣️ Trazar sobre calles reales (OpenStreetMap)",
        value=True,
        help="Usa sentidos viales reales de Puebla y dibuja la ruta doblando por las avenidas."
    )

    st.markdown("---")
    st.markdown("### 🚨 3. Evento en Ruta (En Vivo)")
    incidencia_activa = st.selectbox(
        "Simular zona cerrada en Puebla:",
        [
            "Sin incidencias (Tránsito normal)",
            "Manifestación en Centro Histórico (Zócalo / 5 de Mayo)",
            "Accidente en Autopista México-Puebla (Zona FINSA/VW)",
            "Obras viales en Vía Atlixcáyotl / Angelópolis",
            "🚧 Cerrar manualmente otra parada de la ruta..."
        ],
        help="Bloquea la zona seleccionada, sugiere un destino alterno seguro fuera del cierre y desvía el trazo del mapa para no tocar el área roja."
    )

    info_incidente = None
    idx_sugerencia_inc = 0
    omitir_cerradas_inc = False

    if incidencia_activa == "🚧 Cerrar manualmente otra parada de la ruta...":
        nombres_disp_cerrar = [p["nombre"] for p in puntos_base[1:]]
        elegida_cerrar = st.selectbox("¿Qué parada está cerrada hoy?", nombres_disp_cerrar, key="sel_parada_cerrar_manual")
        nodo_cerrar_obj = puntos_base[nombres_disp_cerrar.index(elegida_cerrar) + 1]
        info_incidente = puebla_data.generar_incidencia_parada_manual(nodo_cerrar_obj)
    elif incidencia_activa != "Sin incidencias (Tránsito normal)":
        info_incidente = puebla_data.CATALOGO_INCIDENCIAS.get(incidencia_activa)

    if info_incidente is not None:
        sugs = info_incidente.get("sugerencias", [])
        opciones_desvio = [f"🔀 Sugerencia {i + 1}: {s['nombre']}" for i, s in enumerate(sugs)]
        opciones_desvio.append("⏭️ Posponer entrega (Omitir nodo cerrado)")
        eleccion_desvio_txt = st.selectbox(
            "Destino alterno sugerido por la IA:",
            opciones_desvio,
            index=0,
            help="Elige a cuál de los puntos seguros fuera del bloqueo quieres redirigir la entrega."
        )
        if eleccion_desvio_txt.startswith("⏭️"):
            omitir_cerradas_inc = True
        else:
            idx_sugerencia_inc = opciones_desvio.index(eleccion_desvio_txt)

    with st.expander("⛽ Costos de Combustible y Mapa"):
        precio_diesel = st.number_input("Precio del combustible ($ MXN/L):", 18.0, 35.0, 24.80, 0.50)
        rendimiento_kml = st.number_input("Rendimiento camioneta (km/L):", 4.0, 18.0, 8.5, 0.5)
        estilo_mapa_sel = st.selectbox("Estilo del mapa:", ["Claro (Calles limpias)", "Modo Oscuro (Noche)"])
        estilo_mapa = "carto-positron" if "Claro" in estilo_mapa_sel else "carto-darkmatter"

    with st.expander("🔬 Detalles técnicos (Opcional para preguntas)"):
        st.caption("Valores internos configurados automáticamente, editables si la profesora pregunta por ellos:")
        tam_poblacion = st.slider("Tamaño de población:", 40, 200, 90, 10)
        generaciones = st.slider("Generaciones evolutivas:", 40, 220, 110, 10)


# ================= REUBICACIÓN POR BLOQUEO Y CÁLCULO REACTIVO =================
puntos_seleccionados, cambios_incidente = puebla_data.reubicar_paradas_en_zona_cerrada(
    puntos_base,
    info_incidente,
    indice_sugerencia=idx_sugerencia_inc,
    omitir_bloqueadas=omitir_cerradas_inc
)
bloqueo_tuple = (
    (info_incidente["lon"], info_incidente["lat"], info_incidente["radio_km"])
    if info_incidente is not None else None
)

clave_puntos = ";".join(f"{p['id']}:{p['lat']}:{p['lon']}" for p in puntos_seleccionados)
matriz_base_dist, matriz_base_tiempo, osrm_conectado = obtener_matrices_puebla_cached(
    clave_puntos, puntos_seleccionados, usar_calles_reales
)

# Penalizar también en la matriz cualquier cruce por la zona roja para que el orden de paradas rodee el cierre
matriz_dist, matriz_tiempo = puebla_data.aplicar_penalizacion_rodeo_matriz(
    puntos_seleccionados, matriz_base_dist, matriz_base_tiempo, info_incidente
)

demandas_lista = [int(p.get("demanda_paquetes", 0)) for p in puntos_seleccionados]
total_paquetes = sum(demandas_lista)

# Ejecutar algoritmos
res_ga = algorithms.ejecutar_algoritmo_genetico(
    matriz_distancias=matriz_dist,
    matriz_tiempos=matriz_tiempo,
    tam_poblacion=tam_poblacion,
    generaciones=generaciones,
    es_memetico=usar_turbo_memetico,
    mutacion_adaptativa=True,
    perfil_optimizacion=prioridad_usuario
)

# Correr también versión sin memético para mostrar la ganancia de la mejora en la pestaña comparativa
res_ga_clasico = algorithms.ejecutar_algoritmo_genetico(
    matriz_distancias=matriz_dist,
    matriz_tiempos=matriz_tiempo,
    tam_poblacion=tam_poblacion,
    generaciones=generaciones,
    es_memetico=False,
    mutacion_adaptativa=False,
    perfil_optimizacion=prioridad_usuario
)

res_nn = algorithms.busqueda_heuristica_vecino_cercano(matriz_dist)
res_azar = algorithms.busqueda_ciega_aleatoria(matriz_dist, num_muestras=10000)
res_exhaustiva = algorithms.busqueda_ciega_exhaustiva(matriz_dist, max_nodos=9) if len(puntos_seleccionados) <= 9 else None

if es_cvrp:
    res_cvrp = algorithms.resolver_cvrp_flotilla(
        puntos=puntos_seleccionados,
        matriz_distancias=matriz_dist,
        matriz_tiempos=matriz_tiempo,
        demandas=demandas_lista,
        num_vehiculos=num_vehiculos,
        capacidad_max_vehiculo=capacidad_vehiculo,
        es_memetico=usar_turbo_memetico,
        perfil_optimizacion=prioridad_usuario
    )
else:
    res_cvrp = None


# ================= ENCABEZADO VISUAL =================
chip_modo = f"🚛 Flotilla ({num_vehiculos} camionetas · máx {capacidad_vehiculo} paq)" if es_cvrp else "🚐 Circuito Único (1 camioneta)"
chip_motor = "⚡ IA Memética (Genético + 2-Opt)" if usar_turbo_memetico else "🧬 Algoritmo Genético Clásico"
chip_calles = "🛣️ Calles Reales OSRM Activo" if (usar_calles_reales and osrm_conectado) else "📐 Red Vial Calibrada (Offline)"

st.markdown(f"""
<div class="hero-box">
    <div class="hero-title">🚚 OptiRoute AI · Planificador Logístico Inteligente de Puebla</div>
    <div class="hero-sub">
        Centro de Distribución <b>UTP Puebla</b> — Optimización de reparto con capacidad vehicular, trazado sobre calles reales y respuesta ante tráfico en vivo.
    </div>
    <div>
        <span class="chip">{chip_modo}</span>
        <span class="chip">{chip_motor}</span>
        <span class="chip">{chip_calles}</span>
        <span class="chip">🎯 {prioridad_usuario}</span>
    </div>
</div>
""", unsafe_allow_html=True)

if info_incidente is not None:
    if cambios_incidente:
        resumen_cambios = " | ".join(
            f"🚫 **{c['original_nombre']}** → ✅ **{c['nuevo_nombre']}**"
            if c["accion"] == "reubicado"
            else f"🚫 **{c['original_nombre']}** → ⏭️ *Entrega pospuesta*"
            for c in cambios_incidente
        )
        st.warning(
            f"**🚨 Zona Cerrada Activa ({incidencia_activa}):** Se detectó destino dentro del bloqueo y la IA trazó automáticamente una **nueva ruta rodeando el círculo rojo** hacia el punto seguro sugerido:\n\n"
            f"{resumen_cambios} *(Puedes cambiar entre las 3 sugerencias en el menú izquierdo)*."
        )
    else:
        st.warning(
            f"**🚨 Zona Cerrada Activa ({incidencia_activa}):** {info_incidente['desc']} "
            "Todas las rutas fueron desviadas por avenidas alternas sin cruzar el área bloqueada."
        )


# ================= PESTAÑAS CLARAS PARA EXPONER =================
tab_mapa, tab_editar, tab_chofer, tab_comparativa = st.tabs([
    "🗺️ Mapa en Vivo y Rutas",
    "✏️ Editar Destinos (Quitar / Cambiar / Agregar)",
    "📲 Enviar al Chofer (QR y Hoja de Ruta)",
    "📊 ¿Por qué gana nuestra IA? (Comparativa)"
])

centro_lat = float(np.mean([p["lat"] for p in puntos_seleccionados]))
centro_lon = float(np.mean([p["lon"] for p in puntos_seleccionados]))


# ----------------- PESTAÑA 2: EDITOR MANUAL DE DESTINOS -----------------
with tab_editar:
    st.subheader("✏️ Personalizar Paradas de la Ruta")
    st.caption(
        "Selecciona cualquier parada predefinida (como Parque FINSA, VW, Angelópolis...) para **eliminarla**, "
        "**reemplazarla por otro destino** o **agregar lugares nuevos** en Puebla. El mapa y las rutas se actualizan solos."
    )

    col_accion1, col_accion2 = st.columns([1.05, 1.15])

    # ---- BLOQUE IZQUIERDO: SELECCIONAR UNA PARADA ACTUAL PARA ELIMINAR O SUSTITUIR ----
    with col_accion1:
        st.markdown("#### 🎯 1. Modificar o Eliminar una Parada Actual")

        paradas_clientes = puntos_base[1:]  # El índice 0 es siempre el Hub UTP
        opciones_paradas = [
            f"#{p['id']} · {p['nombre']} ({p['demanda_paquetes']} paq)"
            for p in paradas_clientes
        ]

        seleccion_txt = st.selectbox(
            "Elige la parada que quieres quitar o cambiar:",
            options=opciones_paradas,
            key="selector_parada_editar"
        )
        idx_sel = opciones_paradas.index(seleccion_txt) + 1
        nodo_sel = puntos_base[idx_sel]

        st.caption(
            f"📍 **Actual:** {nodo_sel['nombre']} — *{nodo_sel.get('direccion', 'Puebla')}* "
            f"(`{nodo_sel['lat']:.4f}, {nodo_sel['lon']:.4f}`)"
        )

        # Botón directo de eliminar
        puede_borrar = len(puntos_base) > 3
        if st.button(
            f"🗑️ Eliminar '{nodo_sel['nombre']}' de la ruta",
            type="secondary",
            use_container_width=True,
            disabled=not puede_borrar,
            help="Deben quedar al menos 2 destinos además de la UTP."
        ):
            nueva_lista = [p for i, p in enumerate(puntos_base) if i != idx_sel]
            st.session_state.paradas_activas = reindexar_paradas(nueva_lista)
            st.toast(f"Se eliminó '{nodo_sel['nombre']}' y se recalculó la ruta.", icon="🗑️")
            st.rerun()

        st.markdown("---")
        st.markdown(f"**🔄 Reemplazar '{nodo_sel['nombre']}' por otro destino:**")

        modo_reemplazo = st.radio(
            "¿De dónde elegir el nuevo destino?",
            [
                "Buscar cualquier lugar o dirección en Puebla",
                "Elegir del catálogo de lugares de Puebla"
            ],
            horizontal=True,
            key="modo_reemplazo_radio"
        )

        if "Buscar" in modo_reemplazo:
            busqueda_reemp = st.text_input(
                "Escribe el lugar en Puebla (ej. Estadio Cuauhtémoc, Sonata, UDLAP, Atlixco, Loreto...):",
                placeholder="Ej. Explanada Puebla o Ciudad Universitaria BUAP",
                key="input_reemplazar_busqueda"
            )
            paq_reemp = st.number_input("Paquetes a entregar:", min_value=1, max_value=150, value=int(nodo_sel["demanda_paquetes"]), key="paq_reemp_busq")
            if st.button("🔄 Sustituir por este destino", type="primary", use_container_width=True, key="btn_sustituir_busq"):
                info_nuevo = puebla_data.buscar_destino_en_puebla(busqueda_reemp)
                if info_nuevo is None:
                    st.error("No se encontró ese lugar. Intenta con un nombre más claro (ej. 'Parque Puebla' o 'UPAEP').")
                else:
                    actualizada = list(puntos_base)
                    actualizada[idx_sel] = {
                        "id": idx_sel,
                        "nombre": info_nuevo["nombre"],
                        "categoria": "Destino Personalizado",
                        "lat": info_nuevo["lat"],
                        "lon": info_nuevo["lon"],
                        "demanda_paquetes": int(paq_reemp),
                        "ventana_horaria": nodo_sel.get("ventana_horaria", "09:00 - 18:00"),
                        "zona": info_nuevo["zona"],
                        "direccion": info_nuevo["direccion"]
                    }
                    st.session_state.paradas_activas = reindexar_paradas(actualizada)
                    st.toast(f"Se cambió '{nodo_sel['nombre']}' por '{info_nuevo['nombre']}'.", icon="✅")
                    st.rerun()
        else:
            nombres_usados = {p["nombre"] for p in puntos_base}
            catalogo_disponible = [p for p in puebla_data.PUNTOS_PUEBLA[1:] if p["nombre"] not in nombres_usados]
            for k_extra, v_extra in puebla_data.LUGARES_RAPIDOS_PUEBLA.items():
                if v_extra["nombre"] not in nombres_usados:
                    catalogo_disponible.append({
                        "nombre": v_extra["nombre"],
                        "categoria": "Punto Urbano Puebla",
                        "lat": v_extra["lat"],
                        "lon": v_extra["lon"],
                        "demanda_paquetes": 18,
                        "ventana_horaria": "09:00 - 18:00",
                        "zona": puebla_data.estimar_zona_puebla(v_extra["lat"], v_extra["lon"]),
                        "direccion": v_extra["direccion"]
                    })

            if catalogo_disponible:
                opc_cat = [f"{c['nombre']} ({c['direccion'].split(',')[0]})" for c in catalogo_disponible]
                elegido_cat_txt = st.selectbox("Selecciona el nuevo punto:", opc_cat, key="sel_cat_reemp")
                elegido_obj = catalogo_disponible[opc_cat.index(elegido_cat_txt)]
                paq_cat = st.number_input("Paquetes a entregar:", min_value=1, max_value=150, value=int(elegido_obj["demanda_paquetes"]), key="paq_reemp_cat")

                if st.button("🔄 Sustituir parada seleccionada", type="primary", use_container_width=True, key="btn_sustituir_cat"):
                    actualizada = list(puntos_base)
                    nuevo_nodo = dict(elegido_obj)
                    nuevo_nodo["demanda_paquetes"] = int(paq_cat)
                    actualizada[idx_sel] = nuevo_nodo
                    st.session_state.paradas_activas = reindexar_paradas(actualizada)
                    st.toast(f"Se reemplazó '{nodo_sel['nombre']}' por '{nuevo_nodo['nombre']}'.", icon="✅")
                    st.rerun()
            else:
                st.info("Todos los puntos del catálogo ya están activos. Usa el buscador libre.")

    # ---- BLOQUE DERECHO: AGREGAR UNA NUEVA PARADA A LA RUTA ----
    with col_accion2:
        st.markdown("#### ➕ 2. Agregar un Nuevo Destino a la Ruta")

        metodo_agregar = st.radio(
            "¿Cómo deseas agregar la parada?",
            ["Buscar por nombre o dirección en Puebla", "Ingresar coordenadas exactas (Lat / Lon)"],
            horizontal=True,
            key="metodo_agregar_radio"
        )

        if "Buscar" in metodo_agregar:
            consulta_nueva = st.text_input(
                "Nombre del cliente, plaza, universidad o colonia:",
                placeholder="Ej. Estadio Cuauhtémoc, Sonata, UPAEP, Mercado Hidalgo...",
                key="input_agregar_busqueda"
            )
            c_ag1, c_ag2 = st.columns(2)
            paq_nuevo = c_ag1.number_input("Demanda (paquetes):", min_value=1, max_value=150, value=20, key="paq_agregar_busq")
            horario_nuevo = c_ag2.text_input("Ventana horaria:", value="09:00 - 18:00", key="hor_agregar_busq")

            if st.button("➕ Buscar y Agregar a la Ruta", type="primary", use_container_width=True, key="btn_agregar_busq"):
                info_enc = puebla_data.buscar_destino_en_puebla(consulta_nueva)
                if info_enc is None:
                    st.error("No se pudo localizar ese destino. Prueba con otro nombre conocido de Puebla.")
                else:
                    nueva_parada = {
                        "id": len(puntos_base),
                        "nombre": info_enc["nombre"],
                        "categoria": "Nuevo Cliente",
                        "lat": info_enc["lat"],
                        "lon": info_enc["lon"],
                        "demanda_paquetes": int(paq_nuevo),
                        "ventana_horaria": horario_nuevo,
                        "zona": info_enc["zona"],
                        "direccion": info_enc["direccion"]
                    }
                    st.session_state.paradas_activas = reindexar_paradas(puntos_base + [nueva_parada])
                    st.toast(f"Agregado: '{info_enc['nombre']}' ({paq_nuevo} paq).", icon="📍")
                    st.rerun()
        else:
            nombre_coord = st.text_input("Nombre del destino:", value="Cliente Especial Puebla", key="nom_coord")
            cc1, cc2, cc3 = st.columns(3)
            lat_manual = cc1.number_input("Latitud:", value=19.0450, format="%.5f", step=0.005)
            lon_manual = cc2.number_input("Longitud:", value=-98.2060, format="%.5f", step=0.005)
            paq_manual = cc3.number_input("Paquetes:", min_value=1, max_value=150, value=15, key="paq_coord")

            if st.button("➕ Agregar Coordenada a la Ruta", type="primary", use_container_width=True, key="btn_agregar_coord"):
                nueva_parada = {
                    "id": len(puntos_base),
                    "nombre": nombre_coord.strip() or "Punto Manual",
                    "categoria": "Coordenada Manual",
                    "lat": float(lat_manual),
                    "lon": float(lon_manual),
                    "demanda_paquetes": int(paq_manual),
                    "ventana_horaria": "09:00 - 18:00",
                    "zona": puebla_data.estimar_zona_puebla(float(lat_manual), float(lon_manual)),
                    "direccion": f"Lat {lat_manual:.4f}, Lon {lon_manual:.4f}"
                }
                st.session_state.paradas_activas = reindexar_paradas(puntos_base + [nueva_parada])
                st.toast(f"Agregado '{nueva_parada['nombre']}'.", icon="📍")
                st.rerun()

        st.markdown("---")
        st.markdown("#### 📋 Tabla Rápida Editable (Edita nombres, paquetes o borra filas)")
        st.caption("También puedes hacer doble clic en cualquier celda para cambiar el nombre o los paquetes, o seleccionar filas a la izquierda y presionar Supr para borrarlas:")

        df_editor_in = pd.DataFrame([
            {
                "Nombre del Destino": p["nombre"],
                "Paquetes": int(p["demanda_paquetes"]),
                "Horario": p.get("ventana_horaria", "09:00 - 18:00"),
                "Latitud": float(p["lat"]),
                "Longitud": float(p["lon"]),
                "Zona": p.get("zona", "Centro"),
                "Dirección": p.get("direccion", "Puebla"),
                "Categoría": p.get("categoria", "Cliente")
            }
            for p in puntos_base[1:]
        ])

        df_editado = st.data_editor(
            df_editor_in,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "Nombre del Destino": st.column_config.TextColumn("Destino", required=True),
                "Paquetes": st.column_config.NumberColumn("Paquetes", min_value=1, max_value=200, step=1, required=True),
                "Horario": st.column_config.TextColumn("Horario"),
                "Latitud": st.column_config.NumberColumn("Lat", format="%.4f", required=True),
                "Longitud": st.column_config.NumberColumn("Lon", format="%.4f", required=True),
                "Zona": st.column_config.SelectboxColumn("Zona", options=["Norte-Autopista", "Norte", "Centro", "Sur-Poniente", "Oriente", "Cholula"]),
                "Dirección": None,
                "Categoría": None,
            },
            key="tabla_interactiva_paradas"
        )

        if st.button("💾 Aplicar cambios de la tabla", use_container_width=True):
            if len(df_editado) < 2:
                st.warning("Debes dejar por lo menos 2 destinos en la tabla.")
            else:
                reconstruida = [dict(puntos_base[0])]
                for _, fila in df_editado.iterrows():
                    lat_f = float(fila["Latitud"]) if pd.notna(fila["Latitud"]) else 19.0437
                    lon_f = float(fila["Longitud"]) if pd.notna(fila["Longitud"]) else -98.1983
                    reconstruida.append({
                        "nombre": str(fila["Nombre del Destino"]),
                        "categoria": str(fila["Categoría"]) if pd.notna(fila.get("Categoría")) else "Cliente Editado",
                        "lat": lat_f,
                        "lon": lon_f,
                        "demanda_paquetes": int(fila["Paquetes"]) if pd.notna(fila["Paquetes"]) else 15,
                        "ventana_horaria": str(fila["Horario"]) if pd.notna(fila.get("Horario")) else "09:00 - 18:00",
                        "zona": str(fila["Zona"]) if pd.notna(fila.get("Zona")) else puebla_data.estimar_zona_puebla(lat_f, lon_f),
                        "direccion": str(fila["Dirección"]) if pd.notna(fila.get("Dirección")) else "Puebla"
                    })
                st.session_state.paradas_activas = reindexar_paradas(reconstruida)
                st.toast("Cambios de la tabla aplicados al mapa.", icon="💾")
                st.rerun()


# ----------------- PESTAÑA 1: MAPA EN VIVO -----------------
with tab_mapa:
    if es_cvrp and res_cvrp is not None:
        dist_total = res_cvrp["distancia_total"]
        tiempo_max_min = res_cvrp["tiempo_jornada_min"] + (len(puntos_seleccionados) - 1) * 6.0 / num_vehiculos
        litros_totales = dist_total / rendimiento_kml
        costo_total = litros_totales * precio_diesel
        co2_total = litros_totales * 2.68

        # Comparación contra rutas sin optimizar
        ahorro_km = max(0.0, res_azar["mejor_distancia"] * 1.15 - dist_total)
        ahorro_pesos = (ahorro_km / rendimiento_kml) * precio_diesel

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Recorrido Total Flota", f"{dist_total:.1f} km", delta=f"-{ahorro_km:.1f} km ahorrados")
        k2.metric("Tiempo en Terminar Todo", f"{int(tiempo_max_min // 60)}h {int(tiempo_max_min % 60)}m", help="Como salen al mismo tiempo, la jornada dura lo que tarda la camioneta con ruta más larga.")
        k3.metric("Paquetes Repartidos", f"{total_paquetes} paq", delta=f"En {num_vehiculos} unidades")
        k4.metric("Gasto en Combustible", f"${costo_total:,.0f} MXN", delta=f"-${ahorro_pesos:,.0f} MXN")
        k5.metric("Cálculo de la IA", f"{res_cvrp['tiempo_ms']:.0f} ms")

        if res_cvrp["hubo_sobrecarga"]:
            st.error(
                f"⚠️ Los {total_paquetes} paquetes superan la capacidad combinada de {num_vehiculos * capacidad_vehiculo} paquetes. "
                "Sube el número de camionetas o la capacidad por unidad en el menú izquierdo."
            )

        # Tarjetas visuales de carga por camioneta
        st.markdown("#### 🚛 Distribución de Carga por Camioneta")
        cols_flota = st.columns(num_vehiculos)

        # Asignar color de camioneta a cada parada para el mapa
        mapa_nodo_a_vehiculo = {0: -1}
        polilineas_flota = []

        for v_idx in range(num_vehiculos):
            ruta_v = res_cvrp["rutas_por_vehiculo"][v_idx]
            carga_v = res_cvrp["cargas_por_vehiculo"][v_idx]
            uso_pct = res_cvrp["utilizaciones_por_vehiculo"][v_idx]
            dist_v = res_cvrp["distancias_por_vehiculo"][v_idx]
            color_hex = COLORES_FLOTA_HEX[v_idx % len(COLORES_FLOTA_HEX)]
            color_rgba = COLORES_FLOTA_RGBA[v_idx % len(COLORES_FLOTA_RGBA)]
            nombre_col = NOMBRES_COLORES[v_idx % len(NOMBRES_COLORES)]

            for n_id in ruta_v[1:]:
                mapa_nodo_a_vehiculo[n_id] = v_idx

            if len(ruta_v) > 1:
                secuencia_cerrada = ruta_v + [0]
                coords_base = tuple((puntos_seleccionados[i]["lon"], puntos_seleccionados[i]["lat"]) for i in secuencia_cerrada)
                camino_vial = obtener_polilinea_cached(coords_base, usar_calles_reales, bloqueo_tuple)
                polilineas_flota.append({
                    "nombre": f"Camioneta #{v_idx + 1} ({nombre_col})",
                    "categoria": f"{carga_v}/{capacidad_vehiculo} paquetes · {dist_v} km",
                    "direccion": "Ruta sobre calles reales",
                    "camino": camino_vial,
                    "color": color_rgba
                })

            paradas_nombres = [puntos_seleccionados[i]["nombre"] for i in ruta_v[1:]]
            resumen_paradas = " → ".join(paradas_nombres) if paradas_nombres else "En reserva (sin paradas asignadas)"

            with cols_flota[v_idx]:
                st.markdown(f"""
                <div class="truck-card" style="border-top: 5px solid {color_hex};">
                    <div style="font-weight:700; font-size:1.05rem; color:#0F172A;">
                        🚛 Camioneta #{v_idx + 1} <span style="color:{color_hex};">({nombre_col})</span>
                    </div>
                    <div style="font-size:0.88rem; color:#475569; margin: 4px 0 8px 0;">
                        <b>{len(paradas_nombres)} clientes</b> · <b>{dist_v:.1f} km</b> · <b>{carga_v}/{capacidad_vehiculo} paq ({uso_pct}%)</b>
                    </div>
                    <div style="background:#E2E8F0; border-radius:99px; height:8px; width:100%; overflow:hidden; margin-bottom:8px;">
                        <div style="background:{color_hex}; width:{min(100.0, uso_pct)}%; height:100%;"></div>
                    </div>
                    <div style="font-size:0.80rem; color:#334155; line-height:1.35;">
                        <b>Ruta:</b> UTP → {resumen_paradas} → UTP
                    </div>
                </div>
                """, unsafe_allow_html=True)

        st.write("")
        # Preparar puntos numerados para el mapa
        filas_mapa = []
        for p in puntos_seleccionados:
            pid = p["id"]
            if pid == 0:
                col_pto = [220, 38, 38, 255]
                rad_pto = 460
                etiq = "UTP"
            else:
                v_asig = mapa_nodo_a_vehiculo.get(pid, 0)
                col_pto = COLORES_FLOTA_RGBA[v_asig % len(COLORES_FLOTA_RGBA)]
                rad_pto = 300
                # Orden dentro de su camioneta
                orden_en_camioneta = res_cvrp["rutas_por_vehiculo"][v_asig].index(pid)
                etiq = str(orden_en_camioneta)

            filas_mapa.append({
                **p,
                "color": col_pto,
                "radio": rad_pto,
                "etiqueta_mapa": etiq
            })

        df_puntos_mapa = pd.DataFrame(filas_mapa)
        capas = construir_capas_mapa_flotilla(df_puntos_mapa, polilineas_flota, info_incidente, cambios_incidente)
        deck = pdk.Deck(
            layers=capas,
            initial_view_state=pdk.ViewState(latitude=centro_lat, longitude=centro_lon, zoom=11.35, pitch=32, bearing=0),
            map_style=estilo_mapa,
            tooltip={"text": "{nombre}\n{categoria}\n📦 Pedido: {demanda_paquetes} paq | 🕒 {ventana_horaria}\n📍 {direccion}"}
        )
        st.pydeck_chart(deck, use_container_width=True)
        st.caption("💡 Pasa el cursor sobre cualquier punto o línea de color para ver el cliente, horario y demanda de paquetes. Los números indican el orden de entrega de cada camioneta.")

    else:
        # MODO UNA SOLA CAMIONETA (TSP) CON ANIMACIÓN SUAVE SOBRE CALLES
        dist_ga = res_ga["mejor_distancia"]
        tiempo_min = res_ga["mejor_tiempo_minutos"] + (len(puntos_seleccionados) - 1) * 6.0
        litros = dist_ga / rendimiento_kml
        costo = litros * precio_diesel
        ahorro_vs_azar_km = max(0.0, res_azar["mejor_distancia"] - dist_ga)
        ahorro_pesos = (ahorro_vs_azar_km / rendimiento_kml) * precio_diesel

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Distancia Óptima", f"{dist_ga:.1f} km", delta=f"-{ahorro_vs_azar_km:.1f} km vs ruta sin IA")
        k2.metric("Duración de Jornada", f"{int(tiempo_min // 60)}h {int(tiempo_min % 60)}m")
        k3.metric("Carga en Camioneta", f"{total_paquetes} paquetes")
        k4.metric("Costo de Diésel", f"${costo:,.0f} MXN", delta=f"-${ahorro_pesos:,.0f} MXN")
        k5.metric("Tiempo de Respuesta IA", f"{res_ga['tiempo_ms']:.0f} ms")

        if total_paquetes > 120:
            st.info(
                f"💡 **Nota para exponer:** Esta ruta lleva **{total_paquetes} paquetes** en una sola camioneta. "
                "Cambia arriba a la izquierda a *'Flotilla con límite de carga'* para mostrar cómo la mejora divide el trabajo entre varias unidades."
            )

        secuencia_cerrada = res_ga["mejor_ruta"] + [0]
        coords_base = tuple((puntos_seleccionados[i]["lon"], puntos_seleccionados[i]["lat"]) for i in secuencia_cerrada)
        polilinea_vial = obtener_polilinea_cached(coords_base, usar_calles_reales, bloqueo_tuple)

        # Numerar paradas según orden de visita
        orden_visita = {nodo_id: paso for paso, nodo_id in enumerate(res_ga["mejor_ruta"])}
        filas_mapa = []
        for p in puntos_seleccionados:
            es_hub = (p["id"] == 0)
            es_alt = bool(p.get("es_alterno", False))
            filas_mapa.append({
                **p,
                "color": [220, 38, 38, 255] if es_hub else ([6, 182, 212, 245] if es_alt else [37, 99, 235, 235]),
                "radio": 460 if es_hub else (350 if es_alt else 300),
                "etiqueta_mapa": "UTP" if es_hub else str(orden_visita.get(p["id"], ""))
            })
        df_puntos_mapa = pd.DataFrame(filas_mapa)

        c_anim1, c_anim2 = st.columns([1, 2.6])
        animar = c_anim1.button("▶️ Simular recorrido de la camioneta", use_container_width=True)
        progreso = c_anim2.slider("Mover camioneta por la ruta (%):", 0, 100, 0, 1)

        placeholder_mapa = st.empty()

        if animar:
            total_pts = len(polilinea_vial)
            paso_salto = max(1, total_pts // 45)
            for idx_p in list(range(0, total_pts, paso_salto)) + [total_pts - 1]:
                pos_actual = polilinea_vial[idx_p]
                rec = polilinea_vial[:idx_p + 1]
                pend = polilinea_vial[idx_p:]
                df_v = pd.DataFrame([{"lon": pos_actual[0], "lat": pos_actual[1], "radio": 380}])
                df_h = pd.DataFrame([{"lon": pos_actual[0], "lat": pos_actual[1], "radio": 760}])
                capas = construir_capas_mapa_unico(df_puntos_mapa, rec, pend, df_v, df_h, info_incidente, cambios_incidente)
                placeholder_mapa.pydeck_chart(pdk.Deck(
                    layers=capas,
                    initial_view_state=pdk.ViewState(latitude=centro_lat, longitude=centro_lon, zoom=11.35, pitch=32, bearing=0),
                    map_style=estilo_mapa,
                    tooltip={"text": "{nombre}\n{categoria}\n📦 {demanda_paquetes} paq | 🕒 {ventana_horaria}"}
                ), use_container_width=True)
                time.sleep(0.04)
        else:
            idx_v = int((progreso / 100.0) * (len(polilinea_vial) - 1))
            pos_actual = polilinea_vial[idx_v]
            rec = polilinea_vial[:idx_v + 1] if progreso > 0 else None
            pend = polilinea_vial[idx_v:] if progreso < 100 else None
            df_v = pd.DataFrame([{"lon": pos_actual[0], "lat": pos_actual[1], "radio": 380}]) if progreso > 0 else None
            df_h = pd.DataFrame([{"lon": pos_actual[0], "lat": pos_actual[1], "radio": 760}]) if progreso > 0 else None

            capas = construir_capas_mapa_unico(df_puntos_mapa, rec, pend, df_v, df_h, info_incidente, cambios_incidente)
            placeholder_mapa.pydeck_chart(pdk.Deck(
                layers=capas,
                initial_view_state=pdk.ViewState(latitude=centro_lat, longitude=centro_lon, zoom=11.35, pitch=32, bearing=0),
                map_style=estilo_mapa,
                tooltip={"text": "{nombre}\n{categoria}\n📦 {demanda_paquetes} paq | 🕒 {ventana_horaria}"}
            ), use_container_width=True)


# ----------------- PESTAÑA 2: ENVIAR AL CHOFER (QR + ITINERARIO) -----------------
with tab_chofer:
    st.subheader("📲 Despacho Directo al Celular del Chofer y Hoja de Ruta")

    if es_cvrp and res_cvrp is not None:
        opciones_camioneta = [f"Camioneta #{v + 1} ({NOMBRES_COLORES[v % 4]})" for v in range(num_vehiculos)]
        camioneta_elegida_txt = st.segmented_control(
            "Selecciona la camioneta para generar su Código QR y ruta:",
            options=opciones_camioneta,
            default=opciones_camioneta[0]
        )
        idx_cam_qr = opciones_camioneta.index(camioneta_elegida_txt) if camioneta_elegida_txt else 0
        indices_ruta_activa = res_cvrp["rutas_por_vehiculo"][idx_cam_qr] + [0]
        titulo_gpx = f"Ruta Camioneta {idx_cam_qr + 1} - OptiRoute Puebla"
    else:
        indices_ruta_activa = res_ga["mejor_ruta"] + [0]
        titulo_gpx = "Ruta Optimizada - OptiRoute Puebla"

    puntos_ruta_activa = [puntos_seleccionados[i] for i in indices_ruta_activa]
    url_google_maps = puebla_data.generar_enlace_google_maps(puntos_ruta_activa)
    qr_bytes = puebla_data.generar_imagen_qr_bytes(url_google_maps)

    col_qr, col_acciones = st.columns([1.05, 2.45])

    with col_qr:
        st.markdown('<div class="qr-box">', unsafe_allow_html=True)
        if qr_bytes is not None:
            st.image(qr_bytes, width=200, caption="Escanea con la cámara de tu celular para abrir la ruta en Google Maps")
        else:
            st.info("Usa el botón de la derecha para abrir Google Maps.")
        st.markdown('</div>', unsafe_allow_html=True)

    with col_acciones:
        st.markdown("#### Navegación Satelital Lista para Salir")
        st.write(
            "El chofer ya no necesita capturar direcciones a mano: al escanear el **Código QR** "
            "se cargan todas las paradas ordenadas directamente en **Google Maps** listas para iniciar el viaje."
        )
        st.link_button("🗺️ Abrir Ruta Completa en Google Maps (1 Clic)", url_google_maps, type="primary", use_container_width=True)

        # Construir tabla limpia de itinerario
        filas_tabla = []
        km_acum = 0.0
        for paso_i in range(len(indices_ruta_activa) - 1):
            id_act = indices_ruta_activa[paso_i]
            id_sig = indices_ruta_activa[paso_i + 1]
            nodo = puntos_seleccionados[id_act]
            tramo_km = matriz_dist[id_act, id_sig]
            km_acum += tramo_km
            filas_tabla.append({
                "Orden": "Salida (Hub)" if paso_i == 0 else f"Entrega #{paso_i}",
                "Cliente / Punto": nodo["nombre"],
                "Zona": nodo.get("zona", "Puebla"),
                "Paquetes": f"{nodo['demanda_paquetes']} paq",
                "Ventana Recepción": nodo.get("ventana_horaria", "08:00 - 18:00"),
                "Siguiente Tramo": f"{tramo_km:.2f} km",
                "Km Acumulados": f"{km_acum:.2f} km"
            })
        filas_tabla.append({
            "Orden": "Regreso",
            "Cliente / Punto": puntos_seleccionados[0]["nombre"],
            "Zona": "Oriente",
            "Paquetes": "Fin de ruta",
            "Ventana Recepción": "-",
            "Siguiente Tramo": "0.00 km",
            "Km Acumulados": f"{km_acum:.2f} km"
        })
        df_hoja_ruta = pd.DataFrame(filas_tabla)

        d1, d2 = st.columns(2)
        csv_buf = io.StringIO()
        df_hoja_ruta.to_csv(csv_buf, index=False)
        d1.download_button(
            "📥 Descargar Hoja de Ruta (Excel / CSV)",
            data=csv_buf.getvalue(),
            file_name="itinerario_optiroute_puebla.csv",
            mime="text/csv",
            use_container_width=True
        )

        gpx_str = puebla_data.generar_gpx_ruta(puntos_ruta_activa, titulo_gpx)
        d2.download_button(
            "🛰️ Descargar Archivo GPS (.GPX)",
            data=gpx_str,
            file_name="ruta_optiroute_puebla.gpx",
            mime="application/gpx+xml",
            use_container_width=True
        )

    st.markdown("#### 📋 Orden Secuencial de Visita")
    st.dataframe(df_hoja_ruta, use_container_width=True, hide_index=True)


# ----------------- PESTAÑA 3: COMPARATIVA DE IA (PARA DEFENDER CON LA PROFA) -----------------
with tab_comparativa:
    st.subheader("📊 Comparativa de Métodos de Búsqueda (Unidad II)")
    st.write(
        "Aquí se demuestra con números reales por qué la mejora del **Algoritmo Memético (Genético + 2-Opt)** "
        "supera al Genético simple, a la búsqueda voraz y a las rutas sin Inteligencia Artificial."
    )

    # Gráfica comparativa lado a lado: Memético vs Genético Clásico
    col_g1, col_g2 = st.columns([1.6, 1.0])
    with col_g1:
        st.markdown("##### Curva de Convergencia: Genético Clásico vs. Nuevo Turbo Memético")
        df_conv = pd.DataFrame({
            "Generación": list(range(1, len(res_ga["historial_mejor_distancia"]) + 1)),
            "Algoritmo Memético Mejorado (GA + 2-Opt)": algorithms.ejecutar_algoritmo_genetico(
                matriz_dist, matriz_tiempo, tam_poblacion, generaciones, es_memetico=True, perfil_optimizacion=prioridad_usuario
            )["historial_mejor_distancia"],
            "Algoritmo Genético Original (Solo OX1)": res_ga_clasico["historial_mejor_distancia"],
        }).set_index("Generación")
        st.line_chart(df_conv, color=["#10B981", "#94A3B8"])

    with col_g2:
        st.markdown("##### ¿Qué logramos al mejorar el algoritmo?")
        st.success(
            f"**Convergencia más rápida:** El modo Memético encontró la ruta óptima en la **generación #{res_ga['generacion_optimo']}**, "
            "eliminando los cruces de calles que al genético simple le tomaban decenas de generaciones corregir."
        )
        ahorro_anual = max(0.0, ((res_azar["mejor_distancia"] - res_ga["mejor_distancia"]) / rendimiento_kml) * precio_diesel * 300)
        co2_anual_ton = max(0.0, ((res_azar["mejor_distancia"] - res_ga["mejor_distancia"]) / rendimiento_kml) * 2.68 * 300 / 1000.0)
        st.metric("Ahorro Anual por Unidad (300 días)", f"${ahorro_anual:,.0f} MXN")
        st.metric("CO₂ Evitado al Año en Puebla", f"{co2_anual_ton:.2f} Toneladas")

    st.markdown("##### Tabla Resumen de Paradigmas Evaluados")
    filas_bench = [
        {
            "Tipo de Búsqueda": "1. IA Mejorada (Algoritmo Memético)",
            "Cómo funciona": "Genético OX1 + Pulido Local 2-Opt + Mutación Adaptativa",
            "Distancia Lograda": f"{res_ga['mejor_distancia']:.2f} km",
            "Tiempo de Cálculo": f"{res_ga['tiempo_ms']:.1f} ms",
            "Resultado": "🏆 Mejor ruta sin cruces viales"
        },
        {
            "Tipo de Búsqueda": "2. IA Original (Genético Clásico)",
            "Cómo funciona": "Solo cruce OX1 y mutaciones al azar",
            "Distancia Lograda": f"{res_ga_clasico['mejor_distancia']:.2f} km",
            "Tiempo de Cálculo": f"{res_ga_clasico['tiempo_ms']:.1f} ms",
            "Resultado": "Muy bueno, pero tarda más en afinar detalles"
        },
        {
            "Tipo de Búsqueda": "3. Búsqueda Heurística (Informada)",
            "Cómo funciona": "Vecino más Cercano (siempre va al punto próximo inmediato)",
            "Distancia Lograda": f"{res_nn['mejor_distancia']:.2f} km",
            "Tiempo de Cálculo": f"{res_nn['tiempo_ms']:.2f} ms",
            "Resultado": "Cae en trampas locales al final del recorrido"
        },
        {
            "Tipo de Búsqueda": "4. Búsqueda Ciega (Muestreo al azar)",
            "Cómo funciona": "Prueba 10,000 combinaciones sin guía inteligente",
            "Distancia Lograda": f"{res_azar['mejor_distancia']:.2f} km",
            "Tiempo de Cálculo": f"{res_azar['tiempo_ms']:.1f} ms",
            "Resultado": "Ruta desordenada y alto gasto de diésel"
        },
        {
            "Tipo de Búsqueda": "5. Búsqueda Ciega Exhaustiva (Fuerza Bruta)",
            "Cómo funciona": "Revisar absolutamente todas las permutaciones posibles",
            "Distancia Lograda": f"{res_exhaustiva['mejor_distancia']:.2f} km" if res_exhaustiva else "Imposible calcular",
            "Tiempo de Cálculo": f"{res_exhaustiva['tiempo_ms']:.1f} ms" if res_exhaustiva else f"Tardaría millones de años ({len(puntos_seleccionados)-1}! rutas)",
            "Resultado": "Exacta hasta 9 puntos; colapsa después"
        }
    ]
    st.dataframe(pd.DataFrame(filas_bench), use_container_width=True, hide_index=True)
