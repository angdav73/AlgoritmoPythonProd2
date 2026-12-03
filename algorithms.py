import itertools
import math
import random
import time
from typing import Dict, List, Tuple, Any, Optional
import numpy as np


def calcular_distancia_ruta(ruta: List[int], matriz_distancias: np.ndarray) -> float:
    """Calcula la distancia total acumulada de un circuito cerrado (inicia y regresa al nodo 0)."""
    if len(ruta) < 2:
        return 0.0
    distancia = 0.0
    n = len(ruta)
    for i in range(n - 1):
        distancia += matriz_distancias[ruta[i], ruta[i + 1]]
    distancia += matriz_distancias[ruta[-1], ruta[0]]
    return float(distancia)


def calcular_tiempo_ruta(ruta: List[int], matriz_tiempos: np.ndarray) -> float:
    """Calcula el tiempo total de conducción de un circuito en minutos."""
    if len(ruta) < 2:
        return 0.0
    tiempo_total = 0.0
    n = len(ruta)
    for i in range(n - 1):
        tiempo_total += matriz_tiempos[ruta[i], ruta[i + 1]]
    tiempo_total += matriz_tiempos[ruta[-1], ruta[0]]
    return float(tiempo_total)


def calcular_fitness_multiobjetivo(
    ruta: List[int],
    matriz_distancias: np.ndarray,
    matriz_tiempos: Optional[np.ndarray] = None,
    peso_distancia: float = 0.7,
    peso_tiempo: float = 0.3
) -> Tuple[float, float, float]:
    """Evalúa distancia y tiempo simultáneamente según la prioridad elegida."""
    distancia = calcular_distancia_ruta(ruta, matriz_distancias)
    if matriz_tiempos is not None:
        tiempo = calcular_tiempo_ruta(ruta, matriz_tiempos)
    else:
        tiempo = (distancia / 38.0) * 60.0

    costo_combinado = peso_distancia * distancia + peso_tiempo * (tiempo * 0.6)
    fitness = 1.0 / (costo_combinado + 1e-9)
    return fitness, distancia, tiempo


def cruce_ordenado_ox1(padre1: List[int], padre2: List[int]) -> List[int]:
    """Cruce de Orden (OX1) especializado para permutaciones sin repetir paradas."""
    n = len(padre1)
    if n <= 2:
        return padre1.copy()

    corte1 = random.randint(0, n - 2)
    corte2 = random.randint(corte1 + 1, n - 1)

    hijo = [-1] * n
    hijo[corte1:corte2 + 1] = padre1[corte1:corte2 + 1]
    segmento_set = set(hijo[corte1:corte2 + 1])

    idx_hijo = (corte2 + 1) % n
    for gen in itertools.chain(padre2[corte2 + 1:], padre2[:corte2 + 1]):
        if gen not in segmento_set:
            hijo[idx_hijo] = gen
            idx_hijo = (idx_hijo + 1) % n

    return hijo


def mutacion_inversion(individuo: List[int], tasa_mutacion: float) -> List[int]:
    """Invierte un sub-tramo de la ruta al azar para deshacer cruces."""
    mutado = individuo.copy()
    if random.random() < tasa_mutacion and len(mutado) > 2:
        i = random.randint(0, len(mutado) - 2)
        j = random.randint(i + 1, len(mutado) - 1)
        mutado[i:j + 1] = reversed(mutado[i:j + 1])
    return mutado


def seleccion_torneo(poblacion: List[List[int]], aptitudes: List[float], k: int = 3) -> List[int]:
    candidatos_indices = random.sample(range(len(poblacion)), k)
    mejor_idx = max(candidatos_indices, key=lambda idx: aptitudes[idx])
    return poblacion[mejor_idx].copy()


def busqueda_local_2opt_rapida(
    ruta: List[int],
    matriz_costo: np.ndarray,
    max_pasos: int = 25
) -> List[int]:
    """Refinamiento local 2-Opt usado dentro del Algoritmo Memético."""
    mejor = ruta.copy()
    mejor_c = calcular_distancia_ruta(mejor, matriz_costo)
    n = len(mejor)
    pasos = 0

    for i in range(1, n - 1):
        for j in range(i + 1, n):
            candidata = mejor[:i] + list(reversed(mejor[i:j + 1])) + mejor[j + 1:]
            c = calcular_distancia_ruta(candidata, matriz_costo)
            if c < mejor_c - 1e-4:
                mejor_c = c
                mejor = candidata
                pasos += 1
                if pasos >= max_pasos:
                    return mejor
    return mejor


def ejecutar_algoritmo_genetico(
    matriz_distancias: np.ndarray,
    matriz_tiempos: Optional[np.ndarray] = None,
    tam_poblacion: int = 90,
    generaciones: int = 110,
    tasa_cruce: float = 0.85,
    tasa_mutacion: float = 0.15,
    tam_torneo: int = 3,
    elitismo: int = 2,
    es_memetico: bool = True,
    mutacion_adaptativa: bool = True,
    perfil_optimizacion: str = "Ahorrar kilómetros",
    seed: int = 42
) -> Dict[str, Any]:
    """
    Algoritmo Genético / Memético.
    Combina evolución poblacional (OX1) con búsqueda local 2-Opt y mutación autoajustable.
    """
    random.seed(seed)
    np.random.seed(seed)
    inicio_tiempo = time.perf_counter()

    num_nodos = matriz_distancias.shape[0]
    nodos_intermedios = list(range(1, num_nodos))

    if "rápido" in perfil_optimizacion.lower() or "tiempo" in perfil_optimizacion.lower():
        peso_dist, peso_tiempo = 0.15, 0.85
    elif "equilibrado" in perfil_optimizacion.lower() or "balance" in perfil_optimizacion.lower():
        peso_dist, peso_tiempo = 0.50, 0.50
    else:
        peso_dist, peso_tiempo = 1.0, 0.0

    # Matriz efectiva para el pulido 2-opt según prioridad
    if matriz_tiempos is not None and peso_tiempo > 0:
        matriz_pulido = peso_dist * matriz_distancias + peso_tiempo * (matriz_tiempos * 0.6)
    else:
        matriz_pulido = matriz_distancias

    poblacion = []
    for _ in range(tam_poblacion):
        ind = nodos_intermedios.copy()
        random.shuffle(ind)
        poblacion.append(ind)

    historial_mejor_distancia = []
    historial_promedio_distancia = []

    mejor_ruta_global = None
    mejor_aptitud_global = -1.0
    mejor_distancia_global = float("inf")
    mejor_tiempo_global = float("inf")
    generacion_hallazgo = 1
    mejoras_memeticas_contador = 0
    tasa_mut_actual = tasa_mutacion

    for gen in range(generaciones):
        distancias = []
        tiempos = []
        aptitudes = []

        for ind in poblacion:
            ruta_completa = [0] + ind
            fit, dist, t_min = calcular_fitness_multiobjetivo(
                ruta_completa, matriz_distancias, matriz_tiempos,
                peso_distancia=peso_dist, peso_tiempo=peso_tiempo
            )
            distancias.append(dist)
            tiempos.append(t_min)
            aptitudes.append(fit)

        idx_mejor_gen = int(np.argmax(aptitudes))
        historial_mejor_distancia.append(distancias[idx_mejor_gen])
        historial_promedio_distancia.append(float(np.mean(distancias)))

        if aptitudes[idx_mejor_gen] > mejor_aptitud_global + 1e-9:
            mejor_aptitud_global = aptitudes[idx_mejor_gen]
            mejor_distancia_global = distancias[idx_mejor_gen]
            mejor_tiempo_global = tiempos[idx_mejor_gen]
            mejor_ruta_global = [0] + poblacion[idx_mejor_gen]
            generacion_hallazgo = gen + 1

        # Mutación Adaptativa: si todos los individuos se parecen demasiado, sube la mutación
        if mutacion_adaptativa and len(distancias) > 1:
            dispersion = float(np.std(distancias))
            if dispersion < 2.2:
                tasa_mut_actual = min(0.40, tasa_mut_actual * 1.08)
            else:
                tasa_mut_actual = max(tasa_mutacion, tasa_mut_actual * 0.95)

        orden_elitismo = sorted(range(len(poblacion)), key=lambda i: aptitudes[i], reverse=True)
        nueva_poblacion = [poblacion[i].copy() for i in orden_elitismo[:elitismo]]

        # Paso Memético: desenredar cruces locales cada 8 generaciones
        if es_memetico and (gen % 8 == 0 or gen == generaciones - 1):
            for e_idx in range(min(2, len(nueva_poblacion))):
                ruta_eval = [0] + nueva_poblacion[e_idx]
                ruta_refinada = busqueda_local_2opt_rapida(ruta_eval, matriz_pulido, max_pasos=25)
                nueva_poblacion[e_idx] = ruta_refinada[1:]
                mejoras_memeticas_contador += 1

        while len(nueva_poblacion) < tam_poblacion:
            padre1 = seleccion_torneo(poblacion, aptitudes, k=tam_torneo)
            padre2 = seleccion_torneo(poblacion, aptitudes, k=tam_torneo)

            if random.random() < tasa_cruce:
                hijo = cruce_ordenado_ox1(padre1, padre2)
            else:
                hijo = padre1.copy()

            hijo = mutacion_inversion(hijo, tasa_mut_actual)
            nueva_poblacion.append(hijo)

        poblacion = nueva_poblacion

    if es_memetico and mejor_ruta_global is not None:
        mejor_ruta_global = busqueda_local_2opt_rapida(mejor_ruta_global, matriz_pulido, max_pasos=60)
        mejor_distancia_global = calcular_distancia_ruta(mejor_ruta_global, matriz_distancias)
        if matriz_tiempos is not None:
            mejor_tiempo_global = calcular_tiempo_ruta(mejor_ruta_global, matriz_tiempos)
        else:
            mejor_tiempo_global = (mejor_distancia_global / 38.0) * 60.0

    tiempo_total_ms = (time.perf_counter() - inicio_tiempo) * 1000
    d_inicial = historial_mejor_distancia[0] if historial_mejor_distancia else mejor_distancia_global
    mejora_pct = max(0.0, ((d_inicial - mejor_distancia_global) / max(1e-6, d_inicial)) * 100.0)

    return {
        "algoritmo": "Algoritmo Memético (Genético + 2-Opt)" if es_memetico else "Algoritmo Genético Clásico",
        "es_memetico": es_memetico,
        "mejor_ruta": mejor_ruta_global,
        "mejor_distancia": mejor_distancia_global,
        "mejor_tiempo_minutos": mejor_tiempo_global,
        "distancia_inicial": d_inicial,
        "mejora_porcentaje": mejora_pct,
        "historial_mejor_distancia": historial_mejor_distancia,
        "historial_promedio_distancia": historial_promedio_distancia,
        "tiempo_ms": tiempo_total_ms,
        "generaciones": generaciones,
        "tam_poblacion": tam_poblacion,
        "generacion_optimo": generacion_hallazgo,
        "mejoras_memeticas": mejoras_memeticas_contador
    }


def resolver_cvrp_flotilla(
    puntos: List[Dict[str, Any]],
    matriz_distancias: np.ndarray,
    matriz_tiempos: Optional[np.ndarray],
    demandas: List[int],
    num_vehiculos: int = 2,
    capacidad_max_vehiculo: int = 100,
    es_memetico: bool = True,
    perfil_optimizacion: str = "Ahorrar kilómetros",
    seed: int = 42
) -> Dict[str, Any]:
    """
    Resuelve el reparto con varias camionetas y límite de carga (CVRP).
    Usa agrupamiento angular desde la UTP (Sweep Algorithm) para que cada camioneta atienda una zona limpia
    del mapa sin cruzarse con las demás, y luego optimiza cada ruta con el Algoritmo Memético.
    """
    random.seed(seed)
    np.random.seed(seed)
    inicio_tiempo = time.perf_counter()

    hub_lat, hub_lon = puntos[0]["lat"], puntos[0]["lon"]
    clientes = list(range(1, len(puntos)))

    # Ordenar clientes por ángulo polar respecto a la UTP para crear zonas geográficas limpias
    clientes_por_angulo = sorted(
        clientes,
        key=lambda idx: math.atan2(puntos[idx]["lat"] - hub_lat, puntos[idx]["lon"] - hub_lon)
    )

    rutas_vehiculos: List[List[int]] = [[] for _ in range(num_vehiculos)]
    cargas_vehiculos = [0 for _ in range(num_vehiculos)]

    # Barrido angular respetando capacidad y equilibrando carga
    total_demanda = sum(demandas[1:])
    meta_por_vehiculo = max(1, total_demanda / num_vehiculos)
    v_actual = 0

    for c in clientes_por_angulo:
        dem_c = demandas[c]
        # Si ya superó la meta promedio o excede capacidad y aún quedan camionetas libres, pasar a la siguiente
        if v_actual < num_vehiculos - 1:
            excede_tope = (cargas_vehiculos[v_actual] + dem_c > capacidad_max_vehiculo)
            supera_meta = (cargas_vehiculos[v_actual] >= meta_por_vehiculo * 0.92 and len(rutas_vehiculos[v_actual]) >= 2)
            if excede_tope or supera_meta:
                v_actual += 1

        # Si el vehículo actual se llenaría pero otro tiene hueco dentro del límite, buscar el más cercano con cupo
        if cargas_vehiculos[v_actual] + dem_c > capacidad_max_vehiculo:
            con_cupo = [v for v in range(num_vehiculos) if cargas_vehiculos[v] + dem_c <= capacidad_max_vehiculo]
            if con_cupo:
                v_destino = min(con_cupo, key=lambda v: cargas_vehiculos[v])
            else:
                v_destino = int(np.argmin(cargas_vehiculos))
        else:
            v_destino = v_actual

        rutas_vehiculos[v_destino].append(c)
        cargas_vehiculos[v_destino] += dem_c

    rutas_optimizadas: List[List[int]] = []
    distancias_por_vehiculo: List[float] = []
    tiempos_por_vehiculo: List[float] = []

    for v_idx in range(num_vehiculos):
        paradas_v = rutas_vehiculos[v_idx]
        if not paradas_v:
            rutas_optimizadas.append([0])
            distancias_por_vehiculo.append(0.0)
            tiempos_por_vehiculo.append(0.0)
            continue

        nodos_v = [0] + paradas_v
        mapeo = {loc: glob for loc, glob in enumerate(nodos_v)}
        sub_dist = matriz_distancias[np.ix_(nodos_v, nodos_v)]
        sub_tiempo = matriz_tiempos[np.ix_(nodos_v, nodos_v)] if matriz_tiempos is not None else None

        if len(paradas_v) == 1:
            circuito_global = [0, paradas_v[0]]
        elif len(paradas_v) <= 3:
            # Con 2-3 paradas evaluamos exacto al instante
            mejor_p = min(
                itertools.permutations(paradas_v),
                key=lambda p: calcular_distancia_ruta([0] + list(p), matriz_distancias)
            )
            circuito_global = [0] + list(mejor_p)
        else:
            res_sub = ejecutar_algoritmo_genetico(
                sub_dist,
                matriz_tiempos=sub_tiempo,
                tam_poblacion=55,
                generaciones=65,
                es_memetico=es_memetico,
                perfil_optimizacion=perfil_optimizacion,
                seed=seed + v_idx
            )
            circuito_global = [mapeo[idx] for idx in res_sub["mejor_ruta"]]

        d_v = calcular_distancia_ruta(circuito_global, matriz_distancias)
        t_v = calcular_tiempo_ruta(circuito_global, matriz_tiempos) if matriz_tiempos is not None else (d_v / 38.0) * 60.0

        rutas_optimizadas.append(circuito_global)
        distancias_por_vehiculo.append(round(d_v, 2))
        tiempos_por_vehiculo.append(round(t_v, 1))

    distancia_total = float(sum(distancias_por_vehiculo))
    tiempo_max_jornada = float(max(tiempos_por_vehiculo)) if tiempos_por_vehiculo else 0.0
    tiempo_ms = (time.perf_counter() - inicio_tiempo) * 1000

    utilizaciones = [
        round((cargas_vehiculos[v] / max(1, capacidad_max_vehiculo)) * 100.0, 1)
        for v in range(num_vehiculos)
    ]
    sobrecarga = any(c > capacidad_max_vehiculo for c in cargas_vehiculos)

    return {
        "algoritmo": "Ruteo de Flotilla con Capacidad (CVRP + Memético)",
        "num_vehiculos": num_vehiculos,
        "capacidad_max_vehiculo": capacidad_max_vehiculo,
        "rutas_por_vehiculo": rutas_optimizadas,
        "distancias_por_vehiculo": distancias_por_vehiculo,
        "tiempos_por_vehiculo": tiempos_por_vehiculo,
        "cargas_por_vehiculo": cargas_vehiculos,
        "utilizaciones_por_vehiculo": utilizaciones,
        "distancia_total": round(distancia_total, 2),
        "tiempo_jornada_min": round(tiempo_max_jornada, 1),
        "hubo_sobrecarga": sobrecarga,
        "tiempo_ms": round(tiempo_ms, 2)
    }


def busqueda_heuristica_vecino_cercano(matriz_distancias: np.ndarray) -> Dict[str, Any]:
    inicio_tiempo = time.perf_counter()
    num_nodos = matriz_distancias.shape[0]
    no_visitados = set(range(1, num_nodos))
    ruta = [0]
    actual = 0

    while no_visitados:
        siguiente = min(no_visitados, key=lambda n: matriz_distancias[actual, n])
        ruta.append(siguiente)
        no_visitados.remove(siguiente)
        actual = siguiente

    distancia = calcular_distancia_ruta(ruta, matriz_distancias)
    tiempo_ms = (time.perf_counter() - inicio_tiempo) * 1000
    return {
        "algoritmo": "Vecino más Cercano (Heurística Voraz)",
        "mejor_ruta": ruta,
        "mejor_distancia": distancia,
        "tiempo_ms": tiempo_ms
    }


def heuristica_2opt_local_search(ruta_inicial: List[int], matriz_distancias: np.ndarray, max_iter: int = 500) -> Dict[str, Any]:
    inicio_tiempo = time.perf_counter()
    mejor_ruta = ruta_inicial.copy()
    mejor_distancia = calcular_distancia_ruta(mejor_ruta, matriz_distancias)
    n = len(mejor_ruta)

    mejora = True
    iteracion = 0
    while mejora and iteracion < max_iter:
        mejora = False
        iteracion += 1
        for i in range(1, n - 1):
            for j in range(i + 1, n):
                nueva_ruta = mejor_ruta[:i] + list(reversed(mejor_ruta[i:j + 1])) + mejor_ruta[j + 1:]
                d = calcular_distancia_ruta(nueva_ruta, matriz_distancias)
                if d < mejor_distancia - 1e-5:
                    mejor_distancia = d
                    mejor_ruta = nueva_ruta
                    mejora = True
                    break
            if mejora:
                break

    tiempo_ms = (time.perf_counter() - inicio_tiempo) * 1000
    return {
        "algoritmo": "Búsqueda Local 2-Opt",
        "mejor_ruta": mejor_ruta,
        "mejor_distancia": mejor_distancia,
        "tiempo_ms": tiempo_ms
    }


def busqueda_ciega_exhaustiva(matriz_distancias: np.ndarray, max_nodos: int = 9) -> Dict[str, Any]:
    inicio_tiempo = time.perf_counter()
    num_nodos = matriz_distancias.shape[0]

    if num_nodos > max_nodos:
        return {
            "algoritmo": "Fuerza Bruta Exhaustiva",
            "mejor_ruta": None,
            "mejor_distancia": None,
            "tiempo_ms": 0.0
        }

    nodos_intermedios = list(range(1, num_nodos))
    mejor_ruta = None
    mejor_distancia = float("inf")
    revisadas = 0

    for perm in itertools.permutations(nodos_intermedios):
        revisadas += 1
        ruta_candidata = [0] + list(perm)
        d = calcular_distancia_ruta(ruta_candidata, matriz_distancias)
        if d < mejor_distancia:
            mejor_distancia = d
            mejor_ruta = ruta_candidata

    tiempo_ms = (time.perf_counter() - inicio_tiempo) * 1000
    return {
        "algoritmo": f"Fuerza Bruta ({revisadas:,} rutas revisadas)",
        "mejor_ruta": mejor_ruta,
        "mejor_distancia": mejor_distancia,
        "permutaciones_evaluadas": revisadas,
        "tiempo_ms": tiempo_ms
    }


def busqueda_ciega_aleatoria(matriz_distancias: np.ndarray, num_muestras: int = 12000, seed: int = 42) -> Dict[str, Any]:
    random.seed(seed)
    inicio_tiempo = time.perf_counter()
    num_nodos = matriz_distancias.shape[0]
    nodos_intermedios = list(range(1, num_nodos))

    mejor_ruta = None
    mejor_distancia = float("inf")

    for _ in range(num_muestras):
        perm = nodos_intermedios.copy()
        random.shuffle(perm)
        ruta_candidata = [0] + perm
        d = calcular_distancia_ruta(ruta_candidata, matriz_distancias)
        if d < mejor_distancia:
            mejor_distancia = d
            mejor_ruta = ruta_candidata

    tiempo_ms = (time.perf_counter() - inicio_tiempo) * 1000
    return {
        "algoritmo": f"Rutas al Azar sin IA ({num_muestras:,} intentos)",
        "mejor_ruta": mejor_ruta,
        "mejor_distancia": mejor_distancia,
        "muestras_evaluadas": num_muestras,
        "tiempo_ms": tiempo_ms
    }
