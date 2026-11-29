"""Skyline: one place in, one 3D page of that district out.

    python scripts/city.py "Burj Khalifa, Dubai" --find        look the place up, print the point, build nothing
    python scripts/city.py "Burj Khalifa, Dubai" --half=850    load the district once and build the page

    --half=N      metres around the point, 250 to 900 (default 500)
    --brand=TEXT  the small text in the corner of the page; --brand= removes it
    --out=DIR     where the page goes (default ./skyline-out/<place>/)
    --fresh       ask the map again instead of using the saved answers

Standard library only. Map data (c) OpenStreetMap contributors, ODbL. The answers are data only, never executed.
"""
import json, math, os, re, shutil, sys, time, zlib, urllib.error, urllib.request, urllib.parse

try: sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(os.path.dirname(HERE), 'page')
OPT, ARGS, argv, i = {}, [], sys.argv[1:], 0
while i < len(argv):
    a = argv[i]
    if a.startswith('--'):
        k, eq, v = a[2:].partition('=')
        if not eq and k in ('half', 'out', 'brand') and i + 1 < len(argv) and not argv[i + 1].startswith('--'):
            i += 1; v = argv[i]
        OPT[k] = v
    else:
        ARGS.append(a)
    i += 1
ADDRESS = ' '.join(ARGS).strip()
if not ADDRESS:
    sys.exit('usage: python city.py "a place or an address" [--find] [--half=500] [--brand=TEXT] [--out=DIR] [--fresh]')
try:
    HALF = min(900.0, max(250.0, float(OPT.get('half') or 500)))
except ValueError:
    sys.exit('--half needs a number of metres, for example --half=700')
FRESH, FIND = 'fresh' in OPT, 'find' in OPT
BRAND = OPT['brand'] if 'brand' in OPT else 'SKYLINE BY @0x_kern'
slug = re.sub(r'[^a-z0-9]+', '-', ADDRESS.lower()).strip('-')[:60] or 'place-%08x' % (zlib.crc32(ADDRESS.encode('utf-8')) & 0xffffffff)
OUTDIR = os.path.abspath(OPT.get('out') or os.path.join('skyline-out', slug))
OSM = os.path.join(OUTDIR, 'osm')
RAW, BOX, GEO = (os.path.join(OSM, n) for n in ('raw.json', 'raw.bbox.json', 'geocode.json'))
OUT = os.path.join(OUTDIR, 'data.js')
UA = {'User-Agent': 'skyline-skill/1.0'}
os.makedirs(OSM, exist_ok=True)


def load(p):
    with open(p, 'rb') as f:
        return json.loads(f.read().decode('utf-8'))


# ---- 1. the address
geo = load(GEO) if os.path.exists(GEO) and not FRESH else {}
if geo.get('q') != ADDRESS:
    url = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode({'q': ADDRESS, 'format': 'jsonv2', 'limit': 1, 'addressdetails': 1, 'accept-language': 'en'})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            hit = json.loads(r.read().decode('utf-8'))
    except Exception as e:
        sys.exit('the geocoder did not answer (' + (str(e) or type(e).__name__)[:80] + '). Wait a minute and run the same command again.')
    if not hit: sys.exit('place not found: ' + ADDRESS + '. Try a fuller name, for example "Eiffel Tower, Paris".')
    h = hit[0]
    geo = {'q': ADDRESS, 'lat': float(h['lat']), 'lon': float(h['lon']), 'name': h.get('display_name', ''),
           'road': (h.get('address') or {}).get('road', ''), 'osm': f"{h.get('osm_type', '')}/{h.get('osm_id', '')}",
           'kind': ' / '.join(x for x in (h.get('category', ''), h.get('type', '')) if x)}
    with open(GEO, 'w', encoding='utf-8') as f:
        json.dump(geo, f, ensure_ascii=False, indent=1)
LAT0, LON0 = geo['lat'], geo['lon']
if FIND:
    print('PLACE  ', ADDRESS)
    print('FOUND  ', geo.get('name', ''))
    print('POINT  ', '%.5f, %.5f' % (LAT0, LON0))
    if len(geo.get('osm', '/')) > 1: print('MAP    ', 'https://www.openstreetmap.org/' + geo['osm'])
    if geo.get('kind'): print('KIND   ', geo['kind'])
    print('Nothing is built yet. If this is the right place, run the same command without --find.')
    sys.exit(0)
KX = 111320.0 * math.cos(math.radians(LAT0)); KY = 110540.0

# ---- 2. the map around it
pad = HALF * math.sqrt(2) + 40
need = [LAT0 - pad / KY, LON0 - pad / KX, LAT0 + pad / KY, LON0 + pad / KX]
have = load(BOX) if os.path.exists(BOX) else None
if FRESH or not os.path.exists(RAW) or not have or not (have[0] <= need[0] and have[1] <= need[1] and have[2] >= need[2] and have[3] >= need[3]):
    S, W, N, E = need
    q = f"""[out:json][timeout:120];
(
  way["building"]({S},{W},{N},{E});
  way["building:part"]({S},{W},{N},{E});
  relation["building"]({S},{W},{N},{E});
  way["highway"~"^(trunk|primary|secondary|tertiary|residential|unclassified|pedestrian|living_street)$"]({S},{W},{N},{E});
  way["leisure"="park"]({S},{W},{N},{E});
  relation["leisure"="park"]({S},{W},{N},{E});
);
out geom;"""
    servers = [os.environ['OVERPASS']] if os.environ.get('OVERPASS') else ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
    body, why = None, []
    for n_try, server in enumerate(servers):             # one request; a busy server gets no second try, the next mirror gets one
        if n_try: time.sleep(2)
        try:
            req = urllib.request.Request(server, data=urllib.parse.urlencode({'data': q}).encode(), headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                got = r.read()
            ans = json.loads(got.decode('utf-8'))
            if not isinstance(ans.get('elements'), list) or str(ans.get('remark', '')).startswith('runtime error'):
                raise ValueError(str(ans.get('remark', 'no elements in the answer'))[:80])
            body = got; break
        except Exception as e:
            why.append(server.split('/')[2] + ': ' + (str(e) or type(e).__name__)[:80])
    if body is None:
        sys.exit('the map servers are busy (' + '; '.join(why) + '). Nothing was saved. Run the same command again in a few minutes.')
    with open(RAW, 'wb') as f: f.write(body)
    with open(BOX, 'w') as f: json.dump(need, f)
els = load(RAW).get('elements', [])


def xy(p):
    return ((p['lon'] - LON0) * KX, (p['lat'] - LAT0) * KY)


# ---- 3. the grid angle: every street segment votes with its length, directions folded to 90 degrees
sx = sy = total = 0.0
for el in els:
    if el['type'] != 'way' or 'highway' not in (el.get('tags') or {}): continue
    g = [xy(p) for p in el.get('geometry') or []]
    for a, b in zip(g, g[1:]):
        if math.hypot((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) > HALF * 1.2: continue
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1: continue
        th = math.atan2(b[1] - a[1], b[0] - a[0])
        sx += L * math.cos(4 * th); sy += L * math.sin(4 * th); total += L
ROT = -math.atan2(sy, sx) / 4
GRID_K = math.hypot(sx, sy) / max(1.0, total)          # 1 = a perfect grid, 0 = no grid at all
if GRID_K < .25: ROT = 0.0                              # no grid here: keep north up
C, Sn = math.cos(ROT), math.sin(ROT)


def uv(p):
    x, y = xy(p)
    return (x * C - y * Sn, x * Sn + y * C)


def num(s):
    if s is None: return None
    s = str(s).strip().lower().replace(',', '.')
    k = 0.3048 if s.endswith("'") or s.endswith('ft') else 1.0
    t = ''
    for ch in s:
        if ch.isdigit() or ch == '.': t += ch
        elif t: break
    try: return float(t) * k
    except ValueError: return None


def cen(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def inside(pt, poly):
    x, y = pt; c = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def rings(el):
    if el['type'] == 'way':
        g = el.get('geometry') or []
        return [[uv(p) for p in g]] if len(g) >= 4 else []
    # a relation: its outer ways can be pieces of one outline, so join them end to end first
    segs = [[(p['lat'], p['lon']) for p in m['geometry']] for m in el.get('members', [])
            if m.get('type') == 'way' and m.get('role') in ('outer', '') and len(m.get('geometry') or []) >= 2]
    out = []
    while segs:
        cur = segs.pop(0)
        while cur[0] != cur[-1]:
            for i, s in enumerate(segs):
                if s[0] == cur[-1]: cur = cur + s[1:]; segs.pop(i); break
                if s[-1] == cur[-1]: cur = cur + s[-2::-1]; segs.pop(i); break
            else: break
        if cur[0] == cur[-1] and len(cur) >= 4: out.append([uv({'lat': a, 'lon': b}) for a, b in cur])
    return out


# ---- 4. sort the answer
builds, parts, roads, parks = [], [], [], []
src = {'height': 0, 'levels': 0, 'none': 0}
for el in els:
    tg = el.get('tags') or {}
    if 'highway' in tg and el['type'] == 'way':
        pts = [uv(p) for p in el.get('geometry') or []]
        if len(pts) < 2 or not any(abs(u) < HALF + 40 and abs(v) < HALF + 40 for u, v in pts): continue
        hw = tg['highway']
        roads.append([27 if hw in ('trunk', 'primary', 'secondary') else 9 if hw == 'pedestrian' else 16, pts, (tg.get('name:en') or tg.get('name', ''))]); continue
    if tg.get('leisure') == 'park':
        for r in rings(el):
            c = cen(r)
            if abs(c[0]) < HALF + 60 and abs(c[1]) < HALF + 60: parks.append(r)
        continue
    is_part = 'building:part' in tg and tg.get('building:part') != 'no'
    if not is_part and 'building' not in tg: continue
    h = num(tg.get('height')); lv = num(tg.get('building:levels'))
    mh = num(tg.get('min_height')) or 0.0
    if not mh and num(tg.get('building:min_level')): mh = num(tg.get('building:min_level')) * 3.4
    for r in rings(el):
        c = cen(r)
        if abs(c[0]) > HALF or abs(c[1]) > HALF: continue
        if h: hh = h; k = 'height'
        elif lv: hh = lv * 3.4 + 2; k = 'levels'
        else: hh = 0.0; k = 'none'
        if not is_part: src[k] += 1
        (parts if is_part else builds).append({'h': hh, 'mh': mh, 'r': r, 'c': c, 'name': (tg.get('name:en') or tg.get('name', '')), 'id': el.get('id', 0), 'hero': 0})

if not builds:
    sys.exit('no buildings are mapped within %d m of this point. Try a bigger --half or a more built-up place.' % HALF)
at_point = any(inside((0.0, 0.0), b['r']) for b in builds)

# the building at the address: the outline around the point, or the nearest one
home = next((b for b in builds if inside((0.0, 0.0), b['r'])), None) or min(builds, key=lambda b: math.hypot(*b['c']))
homes = [b for b in builds if b['id'] == home['id']]                           # a landmark can have several outlines
for b in homes: b['hero'] = 1
for p in parts:
    if any(inside(p['c'], b['r']) for b in homes): p['hero'] = 1

pc = [p['c'] for p in parts]
drawn = []; with_parts = 0
for b in builds:
    xs = [p[0] for p in b['r']]; ys = [p[1] for p in b['r']]
    if any(min(xs) <= c[0] <= max(xs) and min(ys) <= c[1] <= max(ys) and inside(c, b['r']) for c in pc):
        with_parts += 1; continue                                               # its parts are drawn instead
    if not b['h']: b['h'] = 14 + (b['id'] * 2654435761 % 1000) / 1000 * 22      # no height on the map: a plain mid-rise
    drawn.append(b)
drawn += [p for p in parts if p['h']]
drawn = [d for d in drawn if d['h'] > d['mh'] and len(d['r']) >= 4]
if not drawn:
    sys.exit('the map has outlines here but nothing that can be drawn in 3D. Try a bigger --half.')
if not any(d['hero'] for d in drawn):
    min(drawn, key=lambda d: math.hypot(*d['c']))['hero'] = 1

# the street to fly along: the one the address is on, else the nearest named one
norm = lambda s: ''.join(ch for ch in s.lower() if ch.isalnum())
named = {}
for w, pts, name in roads:
    if name: named.setdefault(name, []).extend(p for p in pts if abs(p[0]) < HALF and abs(p[1]) < HALF)
named = {k: v for k, v in named.items() if len(v) >= 2}
road = next((k for k in named if norm(k) == norm(geo.get('road', ''))), None)
if not road:
    span = lambda v: max(max(p[0] for p in v) - min(p[0] for p in v), max(p[1] for p in v) - min(p[1] for p in v))
    cands = [k for k in named if span(named[k]) > HALF]
    road = min(cands, key=lambda k: min(math.hypot(*p) for p in named[k])) if cands else None
P = named[road] if road else [(0.0, -HALF), (0.0, HALF)]
ax = 1 if max(p[1] for p in P) - min(p[1] for p in P) >= max(p[0] for p in P) - min(p[0] for p in P) else 0
bins = {}
for p in P: bins.setdefault(round(p[ax] / 40), []).append(p[1 - ax])
fly = []
for k in sorted(bins):
    side = sum(bins[k]) / len(bins[k])
    fly += [round(side, 1), k * 40.0] if ax else [k * 40.0, round(side, 1)]

f1 = lambda pts: [round(v, 1) for p in pts for v in p]
city = {
    'b': [[round(d['h'], 1), round(d['mh'], 1), f1(d['r'][:-1]), d['hero']] for d in drawn],
    'r': [[w, f1(pts), name] for w, pts, name in roads],
    'p': [f1(r[:-1]) for r in parks],
    'meta': {'address': ADDRESS, 'lat': round(LAT0, 5), 'lon': round(LON0, 5), 'rot': round(math.degrees(ROT), 1), 'grid': round(GRID_K, 2),
             'buildings': len(builds), 'objects': len(drawn), 'withParts': with_parts, 'roads': len(roads), 'streets': len(named), 'parks': len(parks),
             'tallest': round(max(d['h'] for d in drawn), 1), 'home': round(max(d['h'] for d in drawn if d['hero']), 1), 'homeName': home['name'],
             'halfU': HALF, 'halfV': HALF, 'areaKm2': round(4 * HALF * HALF / 1e6, 2),
             'heightTag': src['height'], 'levelsTag': src['levels'], 'noTag': src['none'], 'brand': BRAND, 'atPoint': 1 if at_point else 0,
             'fly': {'name': road, 'axis': 'v' if ax else 'u', 'pts': fly} if road else None},
}
with open(OUT, 'w', encoding='utf-8') as f:
    f.write('window.CITY=' + json.dumps(city, separators=(',', ':'), ensure_ascii=False) + ';\n')
for name in ('index.html', 'three-kit.js'):
    shutil.copyfile(os.path.join(PAGE, name), os.path.join(OUTDIR, name))
m = city['meta']
print('PLACE    ', ADDRESS)
print('FOUND    ', geo.get('name', ''))
print('AREA     ', '%d m around the point, %.2f km2' % (HALF, m['areaKm2']))
print('BUILDINGS', '%d on the map, drawn as %d 3D shapes' % (m['buildings'], m['objects']))
print('STREETS  ', '%d named, %d segments' % (m['streets'], m['roads']))
print('PARKS    ', m['parks'])
print('HEIGHTS  ', '%d from the height on the map, %d from the floor count, %d with neither (drawn as a plain mid-rise, 14 to 36 m)' % (src['height'], src['levels'], src['none']))
print('TALLEST  ', '%s m' % m['tallest'])
print('MAIN     ', (home['name'] or ('the building at the point' if at_point else 'the nearest building to the point')) + ', %s m' % m['home'])
print('FLIGHT   ', road or 'no long named street here: the page circles instead')
print('PAGE     ', os.path.join(OUTDIR, 'index.html'))
