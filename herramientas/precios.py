# Descarga los precios de todas las gasolineras de España (Ministerio para la Transición Ecológica)
# y guarda una versión ligera en precios.json para MiParking.
import json, sys, time, urllib.request

URLS = [
    'https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/',
    'https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/',
]
CABECERAS = {'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0 (MiParking; +https://luiscornejolalupu-svg.github.io/CocheSpot/)'}


def num(v):
    v = (v or '').strip().replace(',', '.')
    try:
        return round(float(v), 3)
    except ValueError:
        return None


def descargar():
    ultimo = None
    for _ in range(3):
        for url in URLS:
            try:
                req = urllib.request.Request(url, headers=CABECERAS)
                with urllib.request.urlopen(req, timeout=90) as r:
                    return json.loads(r.read().decode('utf-8-sig'))
            except Exception as e:  # prueba la otra dirección
                ultimo = e
                print('Fallo', url, e, file=sys.stderr)
        time.sleep(10)
    raise SystemExit(f'No se pudo descargar: {ultimo}')


def convertir(datos):
    estaciones = []
    for e in datos.get('ListaEESSPrecio', []):
        lat, lon = num(e.get('Latitud')), num(e.get('Longitud (WGS84)'))
        if lat is None or lon is None:
            continue
        g95, g98, die, glp = (num(e.get(k)) for k in (
            'Precio Gasolina 95 E5', 'Precio Gasolina 98 E5', 'Precio Gasoleo A', 'Precio Gases licuados del petróleo'))
        if not any((g95, g98, die, glp)):
            continue
        estaciones.append([round(lat, 5), round(lon, 5), (e.get('Rótulo') or '').strip(), (e.get('Dirección') or '').strip().title(),
                           (e.get('Municipio') or '').strip().title(), (e.get('Horario') or '').strip(), g95, g98, die, glp])
    return {'fecha': datos.get('Fecha', ''),
            'campos': ['lat', 'lon', 'rotulo', 'direccion', 'municipio', 'horario', 'g95', 'g98', 'diesel', 'glp'],
            'estaciones': estaciones}


if __name__ == '__main__':
    salida = convertir(descargar())
    if len(salida['estaciones']) < 1000:
        raise SystemExit(f"Datos incompletos: solo {len(salida['estaciones'])} estaciones")
    with open('precios.json', 'w', encoding='utf-8') as f:
        json.dump(salida, f, ensure_ascii=False, separators=(',', ':'))
    print(f"{len(salida['estaciones'])} estaciones, fecha {salida['fecha']}")
