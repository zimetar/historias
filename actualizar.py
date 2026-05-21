import urllib.request
import xml.etree.ElementTree as ET
import json
import re
import os

# =========================================================================
# CONFIGURACIÓN: Aquí añadirás tus novelas para el seguimiento diario.
# Puedes meter tantas como quieras separadas por comas.
# Los IDs se obtienen de las URLs de Scribble Hub o Royal Road.
# =========================================================================
HISTORIAS_A_SEGUIR = [
    {"id": "123456", "titulo": "Novela Ejemplo ScribbleHub", "plataforma": "scribblehub"},
    {"id": "58204", "titulo": "Novela Ejemplo RoyalRoad", "plataforma": "royalroad"}
]
# =========================================================================

def limpiar_html(texto_html):
    if not texto_html: return ""
    # Deja pasar solo texto limpio eliminando scripts molestos para el Kindle
    return re.sub(r'<script\b[^>]*>([\s\S]*?)</script>', '', texto_html)

def obtener_capitulos_del_rss(id_historia, plataforma):
    if plataforma == "scribblehub":
        url_rss = f"https://www.scribblehub.com/rssfeed.php?type=series&sid={id_historia}"
    elif plataforma == "royalroad":
        url_rss = f"https://www.royalroad.com/syndication/fiction/{id_historia}"
    else:
        return []

    try:
        # Cabeceras para camuflar el bot y saltar la protección de Royal Road
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
        }
        req = urllib.request.Request(url_rss, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            xml_data = response.read()
            
        root = ET.fromstring(xml_data)
        capitulos = []
        
        for item in root.findall('.//item'):
            titulo = item.find('title').text
            
            # Royal Road y Scribble Hub usan etiquetas contenedoras ligeramente distintas
            contenido_nodo = item.find('{http://purl.org/rss/1.0/modules/content/}encoded')
            contenido = contenido_nodo.text if contenido_nodo is not None else (item.find('description').text or "")
            
            capitulos.append({
                "titulo": titulo,
                "texto": limpiar_html(contenido)
            })
            
        # Invertimos la lista para que el orden sea cronológico (Capítulo 1 primero)
        capitulos.reverse()
        return capitulos
    except Exception as e:
        print(f"Error al descargar del RSS de {plataforma} (ID: {id_historia}): {e}")
        return []

def extraer_biblioteca_actual():
    """ Lee el index.html existente en GitHub para rescatar lo que ya habías leído """
    if not os.path.exists("index.html"):
        return {"historias": []}
    
    with open("index.html", "r", encoding="utf-8") as f:
        contenido = f.read()
    
    # Buscamos la base de datos actual mediante expresiones regulares
    match = re.search(r'const biblioteca = (\{[\s\S]*?\});', contenido)
    if match:
        try:
            return json.loads(match.group(1))
        except:
            return {"historias": []}
    return {"historias": []}

def procesar_biblioteca():
    # 1. Absorber el historial existente en tu página web
    biblioteca_guardada = extraer_biblioteca_actual()
    biblioteca_final = {"historias": []}

    for h in HISTORIAS_A_SEGUIR:
        id_unico = f"{h['plataforma']}_{h['id']}"
        print(f"Procesando: {h['titulo']}...")
        
        # Buscar si esta novela ya tenía capítulos guardados en el index.html
        historia_existente = next((hist for hist in biblioteca_guardada.get("historias", []) if hist["id"] == id_unico), None)
        caps_historial = historia_existente["capitulos"] if historia_existente else []
        
        # 2. Descargar las últimas actualizaciones disponibles en la web
        caps_nuevos_rss = obtener_capitulos_del_rss(h["id"], h["plataforma"])
        
        # 3. FUSIÓN BLINDADA: Reunir el pasado con lo nuevo sin pisar duplicados
        titulos_guardados = {c["titulo"] for c in caps_historial}
        lista_capitulos_fusionada = list(caps_historial)
        
        for cap in caps_nuevos_rss:
            if cap["titulo"] not in titulos_guardados:
                lista_capitulos_fusionada.append(cap)
                print(f"   -> ¡Nuevo capítulo añadido!: {cap['titulo']}")
        
        # Si la novela tiene contenido (viejos o nuevos), la preservamos en el librero
        if lista_capitulos_fusionada:
            biblioteca_final["historias"].append({
                "id": id_unico,
                "titulo": f"[{h['plataforma'].upper()}] {h['titulo']}",
                "capitulos": lista_capitulos_fusionada
            })

    # 4. Inyectar la base de datos actualizada dentro del código visual del index.html
    with open("index.html", "r", encoding="utf-8") as f:
        html_content = f.read()

    json_str = json.dumps(biblioteca_final, ensure_ascii=False, indent=4)
    nuevo_script = f"const biblioteca = {json_str};"
    html_modificado = re.sub(r'const biblioteca = \{[\s\S]*?\};', nuevo_script, html_content)

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_modificado)
    print("¡Librero digital sincronizado con éxito!")

if __name__ == "__main__":
    procesar_biblioteca()
