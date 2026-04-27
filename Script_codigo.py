# CODIGO TRABAJO OPTIMIZACIÓN II

import pandas as pd
import numpy as np
import unicodedata
import matplotlib.pyplot as plt
import networkx as nx
import random
import time

# ## Carga de datos

# En primer lugar, cargaremos los datos y matrices necesarios para trabajar el problema, que están en los archivos excel proporcionados. 
# Como el formato de los nombres de los pueblos no es el mismo, y no están ordenados de la misma forma, primero necesitaremos realizar 
# una pequeña limpieza y ordenación. Una vez realizado, trabajaremos exclusivamente con los códios de los pueblos en lugar de los nombres, 
# para evitar desordenes y problemas de formato
matriz_habitantes = pd.read_excel("Población Municipios Navarra 2023.xlsx", header=None)
matriz_habitantes = matriz_habitantes.iloc[2:274,0:3]
matriz_habitantes.columns = ['codigo', 'municipio', 'valor']


# Definimos la función para modificar los nombres de los pueblos necesarios y así poder establecer el mismo orden en todos los archivos:
def limpiar_y_reemplazar(nombre):
    nombre = str(nombre).lower()
    nombre = ''.join(c for c in unicodedata.normalize('NFD', nombre)if unicodedata.category(c) != 'Mn')
    nombre = nombre.replace('ñ', 'n')
    nombre = nombre.replace('ü', 'u')
    reemplazos = {"los arcos": "arcos","el busto": "busto","cendea de olza / oltza zendea": "olza","valle de egues / eguesibar": "egues",
                  "guesa / gorza": "guesaz","valle de ollo / ollaran": "ollo","orkoien": "orcoyen","valle de yerri / deierri": "yerri"}
    return reemplazos.get(nombre, nombre)


# Realizamos la limpieza de los nombres, y ordenamos por nombre correctamente como en el resto de archivos:
matriz_habitantes['municipio'] = matriz_habitantes['municipio'].apply(limpiar_y_reemplazar)
matriz_habitantes['codigo'] = matriz_habitantes['codigo'].astype(int)
matriz_habitantes['valor'] = matriz_habitantes['valor'].astype(int)
matriz_habitantes = matriz_habitantes.sort_values(by=matriz_habitantes.columns[1], ascending=True).reset_index(drop=True)
codigos = matriz_habitantes['codigo'].values


# Tomamos los códigos ordenados, y los sustituímos en las matrices que cargamos como dataframe. Asi, trabajaremos solo con los códigos:
matriz_distancias = pd.read_excel("Distancias_Na.xlsx", header=0, index_col=0)
matriz_distancias.columns = codigos
matriz_distancias.index = codigos

matriz_soluciones = pd.DataFrame({'codigo': codigos, 'sede': 0, 'ambulancias': 0, 'codigo_sede': 0})
# ## Representacion grafica de solución

# Función para mostrar gráficamente los municipios y las sedes de una determinada solución
def plot_mapa(matriz_habitantes, matriz_soluciones):
    G = nx.Graph()

    # Agregar nodos (municipios)
    for codigo in matriz_distancias.index:
        G.add_node(codigo, poblacion=matriz_habitantes.loc[matriz_habitantes['codigo'] == codigo, 'valor'].values[0])

    # Agregar aristas (distancias entre municipios)
    umbral_distancia = 40
    for i in matriz_distancias.index:
        for j in matriz_distancias.columns:
            if i != j and matriz_distancias.loc[i, j] <= umbral_distancia:
                G.add_edge(i, j, weight=matriz_distancias.loc[i, j])

    # Dibujar el grafo
    pos = nx.spring_layout(G, seed=42)
    plt.figure(figsize=(12, 12))
    nx.draw_networkx_nodes(G, pos, nodelist=matriz_habitantes['codigo'], node_size=50, node_color='blue', label='Municipios')

    # Dibujar nodos de sedes con tamaño proporcional al número de ambulancias
    sedes = matriz_soluciones[matriz_soluciones['sede'] == 1]
    for _, row in sedes.iterrows():
        nx.draw_networkx_nodes(
            G, pos, nodelist=[row['codigo']],
            node_size = 200 + row['ambulancias'] * 300,
            node_color = 'red', label='Sedes' if 'Sedes' not in plt.gca().get_legend_handles_labels()[1] else ''
        )

    # Etiquetas de los nodos
    nx.draw_networkx_labels(G, pos, labels={codigo: str(codigo) for codigo in G.nodes}, font_size=8)
    plt.title('Solución problema de ambulancias')
    plt.legend(scatterpoints=1, loc='upper right')
    plt.show()


# ## Función objetivo:
def evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, matriz_soluciones):
    n_sedes = matriz_soluciones['sede'].sum()
    n_ambulancias = matriz_soluciones['ambulancias'].sum()

    costo_distancia = 0

    for indice, municipio in matriz_habitantes.iterrows():
        poblacion = municipio['valor']

        codigo_municipio = municipio['codigo']
        codigo_sede = matriz_soluciones.loc[matriz_soluciones['codigo'] == codigo_municipio, 'codigo_sede'].values[0]

        distancia = matriz_distancias.at[codigo_municipio, codigo_sede]

        costo_distancia += poblacion*distancia

    funcion_objetivo = 1.5 * n_sedes + n_ambulancias + 1e-5 * costo_distancia
    return funcion_objetivo

# ## Restricciones:
# ### R1 y R2:
def porcentaje_cubierto(matriz_habitantes, matriz_distancias, matriz_soluciones, limite_km):
    
    #Calcula el porcentaje de población cubierta por una ambulancia dentro de un límite de distancia.
    
    poblacion_total = matriz_habitantes['valor'].sum()
    poblacion_cubierta = 0

    for _, municipio in matriz_habitantes.iterrows():
        codigo_municipio = municipio['codigo']
        poblacion = municipio['valor']

        # Verificar si el municipio está cubierto por una ambulancia dentro del límite de distancia
        codigo_sede = matriz_soluciones.loc[matriz_soluciones['codigo'] == codigo_municipio, 'codigo_sede'].values[0]
        if codigo_sede != 0 and matriz_distancias.at[codigo_sede, codigo_municipio] <= limite_km:
            poblacion_cubierta += poblacion

    porc_cub = (poblacion_cubierta / poblacion_total) * 100
    
    return porc_cub

def validar_restricciones(matriz_habitantes, matriz_distancias, matriz_soluciones):
    
    #Valida las restricciones R1 y R2:

    porcentaje_r1 = porcentaje_cubierto(matriz_habitantes, matriz_distancias, matriz_soluciones, limite_km=40)
    porcentaje_r2 = porcentaje_cubierto(matriz_habitantes, matriz_distancias, matriz_soluciones, limite_km=20)

    cumple_r1 = porcentaje_r1 >= 98
    cumple_r2 = porcentaje_r2 >= 80

    return cumple_r1 and cumple_r2


# ### R3:
def validacion_R3(matriz_soluciones, matriz_habitantes, matriz_distancias):
    pamplona = 201  # índice del hospital

    sedes_activas = matriz_soluciones[matriz_soluciones['sede'] == 1]
    poblacion = matriz_habitantes.set_index('codigo')['valor'].to_dict()

    for _, sede in sedes_activas.iterrows():
        municipio_sede = sede['codigo']
        n_ambulancias = sede['ambulancias']

        if n_ambulancias == 0:
            continue

        municipios_cubiertos = matriz_soluciones[matriz_soluciones['codigo_sede'] == municipio_sede]['codigo'].values
        if len(municipios_cubiertos) == 0:
            continue

        poblac_local = np.array([poblacion[cod] for cod in municipios_cubiertos])
        salidas_diarias = 3 * poblac_local / 100000

        dist_sede_m = matriz_distancias.loc[municipio_sede, municipios_cubiertos].values
        dist_m_pam = matriz_distancias.loc[municipios_cubiertos, pamplona].values

        tiempos_medio = (dist_sede_m + dist_m_pam) / 80 + 1.5
        carga_total = np.sum(salidas_diarias * tiempos_medio)
        carga_por_amb = carga_total / n_ambulancias

        if carga_por_amb > 24:
            return False, municipio_sede
        else:
            p_disp = 1 - carga_por_amb / 24
            probabilidad = 1 - (1 - p_disp) ** n_ambulancias
            if probabilidad < 0.8:
                # print(f'Probabilidad insuficiente para la sede {municipio_sede}: {probabilidad:.2f}')
                return False, municipio_sede

    return True



# ## Primera solución factible:
def actualizar_matriz(matriz_distancias, municipios_cubiertos):
    
    #Elimina de la matriz de distancias los municipios ya cubiertos.
    
    return matriz_distancias.drop(index=municipios_cubiertos, columns=municipios_cubiertos, errors='ignore')

def seleccionar_sede(matriz_distancias, matriz_habitantes, limite_km):

    mejor_sede = None
    mejor_cobertura = 0
    municipios_cubiertos = []
        
    municipios_posibles = list(matriz_distancias.index)
    random.shuffle(municipios_posibles)

    for municipio in municipios_posibles:
        distancias = matriz_distancias.loc[municipio]
        cubiertos = distancias[distancias <= limite_km].index
        poblacion_cubierta = matriz_habitantes.loc[matriz_habitantes['codigo'].isin(cubiertos), 'valor'].sum()

        if poblacion_cubierta > mejor_cobertura:
            mejor_sede = municipio
            mejor_cobertura = poblacion_cubierta
            municipios_cubiertos = cubiertos.tolist()

    return mejor_sede, municipios_cubiertos

def encontrar_primera_solucion_factible(matriz_distancias, matriz_habitantes, matriz_soluciones):
    
    #Encuentra una primera solución factible asignando sedes y cubriendo municipios cumpliendo las restricciones R2 y R1.
    
    matriz_actual = matriz_distancias.copy()

    # Priorizamos cobertura a menos de 20 km (R2)
    umbral = 80
    while porcentaje_cubierto(matriz_habitantes, matriz_distancias, matriz_soluciones, 20) < umbral:
        mejor_sede, municipios_cubiertos = seleccionar_sede(matriz_actual, matriz_habitantes, limite_km=20)
        if mejor_sede is None:
            break
        matriz_soluciones.loc[matriz_soluciones['codigo'] == mejor_sede, 'sede'] = 1
        matriz_soluciones.loc[matriz_soluciones['codigo'] == mejor_sede, 'ambulancias'] = 1
        matriz_soluciones.loc[matriz_soluciones['codigo'].isin(municipios_cubiertos), 'codigo_sede'] = mejor_sede

        # Actualizar la matriz de distancias eliminando los municipios cubiertos
        matriz_actual = actualizar_matriz(matriz_actual, municipios_cubiertos)
    
    # Extender cobertura a menos de 40 km (R1)
    umbral = 98
    while porcentaje_cubierto(matriz_habitantes, matriz_distancias, matriz_soluciones, 40) < umbral:
        mejor_sede, municipios_cubiertos = seleccionar_sede(matriz_actual, matriz_habitantes, limite_km=40)
        if mejor_sede is None:
            break
        matriz_soluciones.loc[matriz_soluciones['codigo'] == mejor_sede, 'sede'] = 1
        matriz_soluciones.loc[matriz_soluciones['codigo'] == mejor_sede, 'ambulancias'] = 1
        matriz_soluciones.loc[matriz_soluciones['codigo'].isin(municipios_cubiertos), 'codigo_sede'] = mejor_sede

        # Actualizar la matriz de distancias eliminando los municipios cubiertos
        matriz_actual = actualizar_matriz(matriz_actual, municipios_cubiertos)

    # Asignar la sede más cercana a los municipios sin sede
    municipios_sin_sede = matriz_soluciones[matriz_soluciones['codigo_sede'] == 0]['codigo']

    for municipio in municipios_sin_sede:
        distancias = matriz_distancias.loc[municipio]
        sedes_actuales = matriz_soluciones[matriz_soluciones['sede'] == 1]['codigo']
        distancias_a_sedes = distancias[sedes_actuales]

        sede_mas_cercana = distancias_a_sedes.idxmin()
        matriz_soluciones.loc[matriz_soluciones['codigo'] == municipio, 'codigo_sede'] = sede_mas_cercana

    # Verificar si se cumple la restricción R3
    while True:
        resultado_R3 = validacion_R3(matriz_soluciones, matriz_habitantes, matriz_distancias)
        if resultado_R3 is True:
            break
        else:
            municipio_sede = resultado_R3[1]  # Obtener el municipio sede que no cumple la restricción
            matriz_soluciones.loc[matriz_soluciones['codigo'] == municipio_sede, 'ambulancias'] += 1 # Incrementar el número de ambulancias en la sede que no cumple

    return matriz_soluciones

# ### Resultado primera solución factible
sol_inicial = matriz_soluciones.copy()
sol_inicial = encontrar_primera_solucion_factible(matriz_distancias, matriz_habitantes, sol_inicial)
fo_inicial = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, sol_inicial)
#print(f'Primera solución factible, F.O: {fo_inicial:.2f}')
#print(f'Cumple R1 y R2: {validar_restricciones(matriz_habitantes, matriz_distancias, sol_inicial)}')
#print(f'Cumple R3: {validacion_R3(sol_inicial, matriz_habitantes, matriz_distancias)}')
#plot_mapa(matriz_habitantes, sol_inicial)


# ## Metaheurística

# ### Implementación BVNS
def shake(solucion, matriz_distancias, k):

    # Podemos optimizar el parametro k. A mayor valor, mayo el radio de movimiento.

    nueva_solucion = solucion.copy()
    sedes_activas = nueva_solucion[nueva_solucion['sede'] == 1]['codigo'].tolist()
    sede_origen = random.choice(sedes_activas)

    # Buscar vecinos dentro de distancia <= k
    vecinos = matriz_distancias.loc[sede_origen]
    vecinos_cercanos = vecinos[vecinos <= k].index.tolist()
    vecinos_cercanos = [v for v in vecinos_cercanos if v != sede_origen]

    if not vecinos_cercanos:
        return nueva_solucion

    # Elegir un municipio destino aleatorio
    municipio_destino = random.choice(vecinos_cercanos)

    # Actualizar la sede: quitar del origen, añadir al destino
    nueva_solucion.loc[nueva_solucion['codigo'] == sede_origen, 'sede'] = 0
    nueva_solucion.loc[nueva_solucion['codigo'] == sede_origen, 'ambulancias'] = 0

    nueva_solucion.loc[nueva_solucion['codigo'] == municipio_destino, 'sede'] = 1
    nueva_solucion.loc[nueva_solucion['codigo'] == municipio_destino, 'ambulancias'] = 1

    # Actualizar todos los municipios a la sede más cercana
    for idx, row in nueva_solucion.iterrows():
        if row['sede'] == 1:
            nueva_solucion.at[idx, 'codigo_sede'] = row['codigo']
        else:
            distancias = matriz_distancias.loc[row['codigo']]
            sedes = nueva_solucion[nueva_solucion['sede'] == 1]['codigo']
            sede_cercana = distancias[sedes].idxmin()
            nueva_solucion.at[idx, 'codigo_sede'] = sede_cercana
    return nueva_solucion

def BVNS(actualSol, matriz_habitantes, matriz_distancias, tiempo_limite, radio):
    
    #Implementación del algoritmo BVNS
    
    start_time = time.time()
    mejor_solucion = actualSol.copy()
    mejor_objetivo = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, mejor_solucion)
    mejor_tiempo = 1000000
    evolucion = [(0, mejor_objetivo)]

    no_mejora=0
    while (time.time() - start_time) < tiempo_limite:
        k = 1
        while k <= 2:
            #Hacer shake de la solucion actual
            shake_valido=False
            while not (shake_valido): #Shake hasta que la solucion sea valida
                if (time.time() - start_time) >= tiempo_limite:
                    return mejor_solucion, mejor_objetivo, mejor_tiempo, evolucion
                if no_mejora >= 10:
                    sol_shaked=shake(mejor_solucion, matriz_distancias, radio*4 if radio == 5 else radio*2)
                    shake_valido=validar_restricciones(matriz_habitantes, matriz_distancias, sol_shaked)
                else:
                    sol_shaked=shake(mejor_solucion, matriz_distancias, radio)
                    shake_valido=validar_restricciones(matriz_habitantes, matriz_distancias, sol_shaked)
            
            # resetear el contador de no mejora
            if no_mejora >= 10:
                no_mejora=0

            if k == 1:
                solucion_mejorada, objetivo_mejorado = best_improvement_1(sol_shaked, matriz_habitantes, matriz_distancias, start_time, tiempo_limite)
            elif k == 2:
                solucion_mejorada, objetivo_mejorado = best_improvement_2(sol_shaked, matriz_habitantes, matriz_distancias, start_time, tiempo_limite)

            # Verificar si se cumple la restricción R3
            while True:
                resultado_R3 = validacion_R3(solucion_mejorada, matriz_habitantes, matriz_distancias)
                if resultado_R3 is True:
                    break
                else:
                    municipio_sede = resultado_R3[1]  # Obtener el municipio sede que no cumple la restricción
                    solucion_mejorada.loc[solucion_mejorada['codigo'] == municipio_sede, 'ambulancias'] += 1 # Incrementar el número de ambulancias en la sede que no cumple
                    objetivo_mejorado = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, solucion_mejorada)

            # Comparar y actualizar la mejor solución
            if objetivo_mejorado < mejor_objetivo:
                if validar_restricciones(matriz_habitantes, matriz_distancias, solucion_mejorada):
                    mejor_tiempo = time.time() - start_time
                    print(f"Mejora detectada: {objetivo_mejorado:.2f} < {mejor_objetivo:.2f} | Tiempo: {mejor_tiempo}")
                    mejor_solucion = solucion_mejorada.copy()
                    mejor_objetivo = objetivo_mejorado.copy()
                    evolucion.append((mejor_tiempo, mejor_objetivo))

                    k = 1  # Reiniciar vecindario
                else:
                    # Si no cumple restricciones, pasar al siguiente vecindario
                    k += 1
                    no_mejora += 1
            else:
                k += 1  # Cambiar vecindario
                no_mejora += 1

    return mejor_solucion, mejor_objetivo, mejor_tiempo, evolucion


def best_improvement_1(actualSol, matriz_habitantes, matriz_distancias, start_time, tiempo_limite):
    
    #Encuentra la mejor solución vecina dentro del vecindario seleccionando una sede aleatoria.
    
    mejor_sol = actualSol.copy()
    mejor_objetivo = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, actualSol)

    # Seleccionar una sede aleatoria
    sedes_actuales = actualSol[actualSol['sede'] == 1]['codigo'].values
    if len(sedes_actuales) == 0:
        return mejor_sol, mejor_objetivo

    tamano_muestra = random.randint(1, 3)

    sedes_a_explorar = random.sample(list(sedes_actuales), tamano_muestra)
    
    for sede in sedes_a_explorar:
        municipios_cubiertos = actualSol[actualSol['codigo_sede'] == sede]['codigo'].values

        # Probar mover la sede a cada municipio cubierto
        for nuevo_sede in municipios_cubiertos:
            nueva_solucion = actualSol.copy()

            # Actualizar la solución: mover la sede
            nueva_solucion.loc[nueva_solucion['codigo'] == sede, ['sede', 'ambulancias']] = [0, 0]
            nueva_solucion.loc[nueva_solucion['codigo'] == nuevo_sede, ['sede', 'ambulancias']] = [1, 1]

            # Reasignar los municipios cubiertos por la sede original
            for municipio in municipios_cubiertos:
                distancias_a_sedes = matriz_distancias.loc[municipio, nueva_solucion[nueva_solucion['sede'] == 1]['codigo']]
                sede_mas_cercana = distancias_a_sedes.idxmin()
                nueva_solucion.loc[nueva_solucion['codigo'] == municipio, 'codigo_sede'] = sede_mas_cercana

            # Evaluar la nueva solución
            nuevo_objetivo = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, nueva_solucion)

            # Actualizar si es mejor
            if nuevo_objetivo < mejor_objetivo:
                mejor_sol = nueva_solucion.copy()
                mejor_objetivo = nuevo_objetivo

    return mejor_sol, mejor_objetivo


def best_improvement_2(actualSol, matriz_habitantes, matriz_distancias, start_time, tiempo_limite):

    #Encuentra la mejor solución vecina añadiendo o eliminando una sede, reasignando municipios según la sede más cercana.

    mejor_sol = actualSol.copy()
    mejor_objetivo = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, actualSol)

    # Pasamos a un vecindario (añadir o eliminar) de forma aleatoria
    operacion = random.choice(['añadir', 'eliminar'])

    if operacion == 'añadir':
        municipios_no_cubiertos = actualSol[actualSol['codigo_sede'] != actualSol['codigo']]['codigo'].values
        if len(municipios_no_cubiertos) > 0:
            nuevo_sede = random.choice(municipios_no_cubiertos)
            nueva_solucion = actualSol.copy()

            # Añadir la nueva sede
            nueva_solucion.loc[nueva_solucion['codigo'] == nuevo_sede, ['sede', 'ambulancias']] = [1, 1]

            # Reasignar todos los municipios al municipio con sede más cercano
            for municipio in nueva_solucion['codigo']:
                distancias_a_sedes = matriz_distancias.loc[municipio, nueva_solucion[nueva_solucion['sede'] == 1]['codigo']]
                sede_mas_cercana = distancias_a_sedes.idxmin()
                nueva_solucion.loc[nueva_solucion['codigo'] == municipio, 'codigo_sede'] = sede_mas_cercana

            # Evaluar la nueva solución
            nuevo_objetivo = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, nueva_solucion)

            # Actualizar si es mejor
            if nuevo_objetivo < mejor_objetivo:
                mejor_sol = nueva_solucion.copy()
                mejor_objetivo = nuevo_objetivo

    elif operacion == 'eliminar':
        sedes_actuales = actualSol[actualSol['sede'] == 1]['codigo'].values
        if len(sedes_actuales) > 0:
            sede_a_eliminar = random.choice(sedes_actuales)
            nueva_solucion = actualSol.copy()

            # Eliminar la sede
            nueva_solucion.loc[nueva_solucion['codigo'] == sede_a_eliminar, ['sede', 'ambulancias']] = [0, 0]

            # Reasignar todos los municipios al municipio con sede más cercano
            for municipio in nueva_solucion['codigo']:
                distancias_a_sedes = matriz_distancias.loc[municipio, nueva_solucion[nueva_solucion['sede'] == 1]['codigo']]
                sede_mas_cercana = distancias_a_sedes.idxmin()
                nueva_solucion.loc[nueva_solucion['codigo'] == municipio, 'codigo_sede'] = sede_mas_cercana

            # Evaluar la nueva solución
            nuevo_objetivo = evaluar_funcion_objetivo(matriz_habitantes, matriz_distancias, nueva_solucion)

            # Actualizar si es mejor
            if nuevo_objetivo < mejor_objetivo:
                mejor_sol = nueva_solucion.copy()
                mejor_objetivo = nuevo_objetivo

    return mejor_sol, mejor_objetivo


# ## Mejor solución
# Replicamos la mejor de las soluciones obtenidas mediante la semilla obtenida en las pruebas del jupyter
radio = 10
tiempo_limite = 300
semilla = 403649
random.seed(semilla)

sol_inicial = matriz_soluciones.copy()
primera_sol = encontrar_primera_solucion_factible(matriz_distancias, matriz_habitantes, sol_inicial)
mejor_solucion_global, mejor_objetivo, mejor_tiempo, evo = BVNS(primera_sol, matriz_habitantes, matriz_distancias, tiempo_limite, radio)

print(f"SOL FINAL - Función objetivo: {mejor_objetivo:.2f} | Tiempo: {mejor_tiempo:.2f}")
plot_mapa(matriz_habitantes, mejor_solucion_global)
# Mejor sol: 76.87

# ## Pasar a excel:
mejor_solucion_global.rename(columns={
    'codigo': 'Cod. Municipio',
    'sede': 'Sede (0: NO, 1: SI)',
    'ambulancias': 'NumAmbulancias',
    'codigo_sede': 'Cod. Sede'
}, inplace=True)

mejor_solucion_global = mejor_solucion_global.sort_values(by="Cod. Municipio", ascending=True)
mejor_solucion_global.to_excel("solution.xlsx", index=False)

