#!/usr/bin/env python3
"""Descarga de OpenStreetMap las líneas de transporte público de Sevilla y su área
(bus, metro, tranvía, cercanías) con sus paradas y recorridos, y las guarda en
transporte-sevilla.json para que la app responda al instante sin servidores externos.

Se ejecuta en GitHub Actions (semanal). Uso local: python3 herramientas/transporte.py [entrada.json]
"""
import json, math, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

S, W, N, E = 37.20, -6.30, 37.62, -5.70          # Sevilla y área metropolitana
TIPOS = 'bus|trolleybus|tram|subway|light_rail|train'
SERVIDORES = ['https://overpass-api.de/api/interpreter',
              'https://overpass.private.coffee/api/interpreter',
              'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
              'https://overpass.kumi.systems/api/interpreter']
SALIDA = 'transporte-sevilla.json'
TOL = 0.00006       # simplificación del recorrido (~6 m)
M = 0.03            # margen alrededor del área para recortar recorridos largos

CONSULTA = ('[out:json][timeout:900];'
            'rel[type=route][route~"^(%s)$"](%s,%s,%s,%s)->.r;'
            '.r out geom;node(r.r);out;') % (TIPOS, S, W, N, E)


def descargar():
    datos = urllib.parse.urlencode({'data': CONSULTA}).encode()
    for vuelta in range(3):
        for url in SERVIDORES:
            try:
                req = urllib.request.Request(url, data=datos, headers={'User-Agent': 'MiParking/2.0 (hola@n12labs.com)'})
                with urllib.request.urlopen(req, timeout=960) as r:
                    j = json.load(r)
                if j.get('elements'):
                    print('Datos de', url, '-', len(j['elements']), 'elementos')
                    return j
            except Exception as e:
                print('Falló', url, e)
        time.sleep(60)
    raise SystemExit('Ningún servidor respondió')


def dentro(la, lo, m=0.0):
    return S - m <= la <= N + m and W - m <= lo <= E + m


def simplificar(pts):
    """Douglas-Peucker iterativo."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    pila = [(0, len(pts) - 1)]
    while pila:
        a, b = pila.pop()
        (y1, x1), (y2, x2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1e-12
        idx, dm = -1, 0.0
        for i in range(a + 1, b):
            y, x = pts[i]
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / L
            if d > dm:
                idx, dm = i, d
        if dm > TOL and idx > 0:
            keep[idx] = True; pila += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def r5(v):
    return round(v, 5)


def construir(j):
    nodos = {e['id']: e for e in j['elements'] if e['type'] == 'node'}
    rels = [e for e in j['elements'] if e['type'] == 'relation']
    lineas, paradas, rejilla = [], [], {}

    def parada(nid, la, lo):
        t = (nodos.get(nid) or {}).get('tags', {})
        nombre = t.get('name') or t.get('ref') or ''
        clave = (nombre.lower(), round(la * 2500), round(lo * 2500))   # ~40 m
        if clave not in rejilla:
            rejilla[clave] = len(paradas)
            paradas.append({'n': nombre, 'a': r5(la), 'o': r5(lo), 'l': []})
        return rejilla[clave]

    for r in rels:
        t = r.get('tags', {})
        if t.get('route') == 'train' and 'cercan' not in (t.get('network', '') + t.get('name', '')).lower():
            continue                                            # solo trenes de cercanías
        ms = r.get('members', [])
        # Recorrido: vías en orden, recortadas al área
        segs = []
        for m in ms:
            if m.get('type') == 'way' and m.get('geometry') and 'platform' not in (m.get('role') or ''):
                seg = [(p['lat'], p['lon']) for p in m['geometry'] if dentro(p['lat'], p['lon'], M)]
                if len(seg) < 2:
                    continue
                if segs and segs[-1][-1] == seg[0]:
                    segs[-1].extend(seg[1:])
                elif segs and segs[-1][-1] == seg[-1]:
                    segs[-1].extend(reversed(seg[:-1]))
                else:
                    segs.append(seg)
        g = [[[r5(a), r5(b)] for a, b in simplificar(s)] for s in segs]
        # Paradas en orden: andenes si los hay; si no, posiciones de parada
        cand = [m for m in ms if m.get('type') == 'node' and 'lat' in m]
        anden = [m for m in cand if 'platform' in (m.get('role') or '')]
        usar = anden or [m for m in cand if 'stop' in (m.get('role') or '')]
        p = []
        for m in usar:
            if not dentro(m['lat'], m['lon']):
                continue
            k = parada(m['ref'], m['lat'], m['lon'])
            if not p or p[-1] != k:
                p.append(k)
        if len(p) < 2 and not g:
            continue
        li = len(lineas)
        col = t.get('colour', '')
        lineas.append({'r': t.get('ref', ''), 't': t.get('route', ''), 'n': t.get('name', ''),
                       'f': t.get('from', ''), 'to': t.get('to', ''), 'net': t.get('network', ''),
                       'c': col if col.startswith('#') else '', 'g': g, 'p': p})
        for k in set(p):
            paradas[k]['l'].append(li)

    return {'v': 1, 'gen': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
            'bbox': [S, W, N, E], 'fuente': '© OpenStreetMap (ODbL)',
            'lineas': lineas, 'paradas': paradas}


if __name__ == '__main__':
    j = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else descargar()
    out = construir(j)
    if len(out['lineas']) < 20 and len(sys.argv) == 1:
        raise SystemExit('Muy pocas líneas (%d): no se guarda' % len(out['lineas']))
    with open(SALIDA, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print('Guardado', SALIDA, '-', len(out['lineas']), 'líneas,', len(out['paradas']), 'paradas')
