#!/usr/bin/env python3
"""MINKEN (Zombie we wsi): serwer gry, wersja testowa.

Uruchomienie:
    pip install flask
    python3 server.py            # http://localhost:8029

Stan gry jest trzymany w pamieci. Restart serwera kasuje wszystkie gry.
Telefony pytaja serwer co ok. 2 sekundy (POST /api/sync) i dostaja tylko to,
co ich rola ma prawo widziec, wiec nie da sie podejrzec mapy drugiej strony.
"""
import json
import pickle
import math
import os
import random
import secrets
import threading
import time
import urllib.parse
import urllib.request

from flask import Flask, jsonify, request, send_from_directory

HERE = os.path.dirname(os.path.abspath(__file__))
# Frontend lezy obok, w ../frontend. Ten sam folder wrzucasz na GitHub Pages.
FRONT = next((d for d in (os.path.join(HERE, "..", "minken"), os.path.join(HERE, "..", "frontend")) if os.path.isdir(d)),
             os.path.join(HERE, "..", "frontend"))
app = Flask(__name__, static_folder=FRONT, static_url_path="")

LOCK = threading.RLock()
GAMES = {}

# ---------------------------------------------------------------- miejsce gry
# Srodek Minkowic Olawskich. Nowa gra dostaje od razu okragla granice wokol
# tego punktu i 4 skrzynki z bateriami. Host moze wszystko przesunac w lobby.
# Dokladna meta (dom hosta) jest w pliku meta.json obok serwera, np. [51.02, 17.46],
# zeby nie trafila do publicznego repo. Bez pliku meta stoi na srodku Minkowic.
HOME = [51.0202, 17.4606]
try:
    with open(os.path.join(HERE, "meta.json"), encoding="utf-8") as _f:
        _m = json.load(_f)
        HOME = [float(_m[0]), float(_m[1])]
except (OSError, ValueError, TypeError, IndexError):
    pass
HOME_RADIUS_M = 900       # promien domyslnej granicy
HOME_BOX_M = 450          # jak daleko od srodka stoja domyslne skrzynki

# ---------------------------------------------------------------- ustawienia
# Wszystkie czasy w sekundach, odleglosci w metrach.
DEFAULTS = {
    "duration": 7200,        # cala gra razem z ucieczka na start (2 h); przetrwac do konca = wygrana ludzi
    "head_start": 600,       # tyle ocalali maja na ucieczke, zanim zombie ruszy
    "scan_survivors": 60,    # co ile zombie widza, gdzie sa ocalali (na poczatku gry)
    "out_infect": 60,        # tyle sekund poza strefa i sygnal nie siega: zostajesz zombie (0 = tylko widac cie na zywo)
    "scan_slow": 3,          # na koniec (najmniejsza strefa) skan jest tyle razy rzadszy; 1 = zawsze tak samo
    "scream_cd": 300,        # co ile jeden zombie moze zawyc
    "heartbeat_m": 100,      # z jakiej odleglosci ocalaly slyszy bicie serca (0 = wylaczone)
    "radar_start": 4,        # ile ladunkow radaru ma ocalaly na starcie
    "radar_max": 0,          # ile klisz mozna nosic naraz (0 = bez limitu)
    "radar_range": 300,      # zasieg radaru
    "quiz_n": 3,             # ile pytan przy skrzynce; kazda dobra odpowiedz = 1 klisza
    "box_cd": 600,           # po ilu sekundach ten sam gracz moze znow otworzyc ta sama skrzynke
    "shrink_stages": 4,      # ile razy strefa sie kurczy
    "final_radius": 150,     # promien strefy na koniec, wokol mety (domu)
    "shrink_smooth": 1,      # 1 = strefa zwija sie powoli i plynnie przez cala gre, 0 = skokami (etapy z alarmem)
    "zone_max": 2000,        # strefa na start: najwyzej tyle metrow od mety (obcina lasy i dalekie pola); 0 = cala granica
    "final_hold": 900,       # tyle sekund przed koncem strefa ma juz koncowy rozmiar
    "lost_infect": 600,      # ocalaly bez zasiegu tyle sekund zamienia sie w zombie (0 = wylaczone)
    "tasks_goal": 40,        # tyle zadan na mapie trzeba zrobic, zeby naprawic nadajnik (= wygrana ludzi)
    "tasks_total": 50,       # tyle punktow z zadaniami rozklada sie po mapie (troche wiecej, bo strefa sie kurczy)
    "task_cd": 60,           # zabezpieczenie: po kazdym zadaniu gracz czeka tyle sekund, zanim zrobi nastepne
    "task_gap": 40,          # zabezpieczenie: nastepne zadanie musi byc co najmniej tyle metrow od poprzedniego
    "task_lock": 180,        # po zlej odpowiedzi ten punkt jest dla gracza zablokowany na tyle sekund
    "balloon_time": 1800,    # ostatni czlowiek ma tyle sekund, zeby dobiec do balonu
    "first": "host",         # "host", "random" albo id gracza, ktory zaczyna jako zombie
    "host_plays": 1,         # 0 = host tylko prowadzi gre (np. z komputera) i widzi wszystkich, nie gra
}
LIMITS = {
    "host_plays": (0, 1),
    "duration": (60, 6 * 3600),
    "head_start": (0, 3600),
    "scan_survivors": (5, 1800),
    "scan_slow": (1, 10),
    "out_infect": (0, 1800),
    "scream_cd": (5, 3600),
    "heartbeat_m": (0, 300),
    "radar_start": (0, 20),
    "radar_max": (0, 99),
    "radar_range": (50, 1000),
    "quiz_n": (1, 10),
    "box_cd": (0, 3600),
    "shrink_stages": (0, 12),
    "final_radius": (30, 2000),
    "zone_max": (0, 8000),
    "shrink_smooth": (0, 1),
    "final_hold": (0, 3600),
    "lost_infect": (0, 1800),
    "tasks_goal": (0, 200),
    "tasks_total": (0, 200),
    "task_lock": (0, 1800),
    "task_cd": (0, 1800),
    "task_gap": (0, 1000),
    "balloon_time": (60, 7200),
}
COUNTDOWN_MS = 10_000     # odliczanie po kliknieciu Start
OFFLINE_MS = 60_000       # po tylu ms bez kontaktu gracz ma "brak sygnalu"
OUT_GRACE_MS = 30_000     # tyle mozna byc poza strefa, zanim zombie zobacza cie na zywo
BOT_CATCH_M = 8           # boty lapia (i daja sie zlapac) z tej odleglosci
BOX_RADIUS_M = 30         # z tej odleglosci mozna otworzyc skrzynke
SHRINK_MOVE_MS = 60_000   # jedno kurczenie strefy trwa minute
SHRINK_WARN_MS = 60_000   # ostrzezenie minute przed kurczeniem
QUIZ_TIME_MS = 5 * 60_000 # na odpowiedzi przy skrzynce masz 5 minut
TASK_RADIUS_M = 30        # z tej odleglosci mozna zrobic zadanie
BALLOON_RADIUS_M = 25     # tak blisko balonu trzeba dobiec
BALLOON_MIN_M = 400       # balon pojawia sie co najmniej tak daleko od ostatniego czlowieka (jesli sie da)
ZONE_FILE = os.path.join(HERE, "strefa.json")       # zapamietana granica wsi
SAVE_FILE = os.path.join(HERE, "zapis.json")        # pelny zapis z przycisku "Zapisz wszystko" (granica, punkty, ustawienia)
LAYOUT_FILE = os.path.join(HERE, "uklad.json")      # zapamietane skrzynki, zadania i meta z ostatniego lobby
QUIZ_FILE = os.path.join(HERE, "pytania.txt")       # pytania do skrzynek
VILLAGE_QUERY = "Minkowice Oławskie, gmina Jelcz-Laskowice"
MAX_PLAYERS = 40
MAX_BOTS = 12
MAX_BOXES = 8
CODE_LETTERS = "ABCDEFGHJKLMNPRSTUWXYZ"


def now_ms():
    return int(time.time() * 1000)


def offset(pt, north_m, east_m):
    """Punkt przesuniety o tyle metrow na polnoc i na wschod."""
    return [round(pt[0] + north_m / 111_320, 6),
            round(pt[1] + east_m / (111_320 * math.cos(math.radians(pt[0]))), 6)]


def delta_m(a, b):
    """Wektor (na wschod, na polnoc) w metrach z punktu a do punktu b."""
    lat = math.radians((a[0] + b[0]) / 2)
    return (b[1] - a[1]) * 111_320 * math.cos(lat), (b[0] - a[0]) * 111_320


def dist_m(a, b):
    return math.hypot(*delta_m(a, b))


def in_poly(pt, poly):
    y, x = pt[0], pt[1]
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        yi, xi = poly[i]
        yj, xj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def default_zone():
    return [offset(HOME, HOME_RADIUS_M * math.cos(a), HOME_RADIUS_M * math.sin(a))
            for a in (math.tau * i / 28 for i in range(28))]


def default_boxes():
    d = HOME_BOX_M
    return [offset(HOME, d, 0), offset(HOME, 0, d), offset(HOME, -d, 0), offset(HOME, 0, -d)]


def simplify(pts, tol_m=12, max_pts=150):
    """Upraszcza obrys (Douglas-Peucker w metrach), zeby telefony nie dostawaly tysiecy punktow."""
    if len(pts) < 4:
        return pts
    # zamkniety obrys (pierwszy punkt == ostatni, tak przychodzi z OpenStreetMap): Douglas-Peucker
    # miedzy dwoma identycznymi koncami zgubilby wszystko i zostawilby jeden punkt. Dzielimy go wiec
    # w punkcie najdalszym od startu i upraszczamy obie polowki.
    ring = pts[:-1] if pts[0] == pts[-1] else pts[:]
    far = max(range(len(ring)), key=lambda i: math.hypot(*delta_m(ring[0], ring[i])))
    pts = ring + [ring[0]]
    o = pts[0]

    def xy(p):
        return delta_m(o, p)

    def rec(a, b, out):
        ax, ay = xy(pts[a]); bx, by = xy(pts[b])
        best, bi = -1, None
        for i in range(a + 1, b):
            px, py = xy(pts[i])
            dx, dy = bx - ax, by - ay
            L = math.hypot(dx, dy) or 1e-9
            d = abs(dy * px - dx * py + bx * ay - by * ax) / L
            if d > best:
                best, bi = d, i
        if bi is not None and best > tol:
            rec(a, bi, out); out.append(pts[bi]); rec(bi, b, out)

    tol = tol_m
    while True:
        out = [pts[0]]
        rec(0, far, out)
        if far:
            out.append(pts[far])
        rec(far, len(pts) - 1, out)
        out.append(pts[-1])
        if len(out) <= max_pts:
            break
        tol *= 1.5
    if out[0] == out[-1]:
        out.pop()
    return [[round(p[0], 6), round(p[1], 6)] for p in out]


def ring_area(ring):
    o = ring[0]
    a = 0.0
    for i in range(len(ring)):
        x1, y1 = delta_m(o, ring[i]); x2, y2 = delta_m(o, ring[(i + 1) % len(ring)])
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def fetch_village_zone():
    """Pobiera prawdziwe granice wsi z OpenStreetMap (Nominatim). Zwraca liste [lat, lng] albo None."""
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({
        "q": VILLAGE_QUERY, "format": "jsonv2", "polygon_geojson": 1,
        "polygon_threshold": 0.00005, "limit": 8, "countrycodes": "pl"})
    req = urllib.request.Request(url, headers={"User-Agent": "MINKEN-zombie-game/1.0 (prywatna gra urodzinowa)"})
    with urllib.request.urlopen(req, timeout=12) as r:
        results = json.load(r)
    best = None
    for res in results:
        gj = res.get("geojson") or {}
        polys = []
        if gj.get("type") == "Polygon":
            polys = [gj["coordinates"]]
        elif gj.get("type") == "MultiPolygon":
            polys = gj["coordinates"]
        for poly in polys:
            ring = [[c[1], c[0]] for c in poly[0]]
            if len(ring) < 4:
                continue
            area = ring_area(ring)
            if 0.2e6 < area < 40e6 and (best is None or area > best[0]):
                best = (area, ring)
    if best:
        return simplify(best[1])
    return fetch_village_zone_overpass()


def stitch(ways):
    """Skleja kawalki granicy (linie z Overpass) w jeden zamkniety obrys."""
    ways = [w[:] for w in ways if len(w) >= 2]
    if not ways:
        return None
    ring = ways.pop(0)
    while ways:
        end = ring[-1]
        for i, w in enumerate(ways):
            if w[0] == end:
                ring += w[1:]
            elif w[-1] == end:
                ring += w[::-1][1:]
            else:
                continue
            ways.pop(i)
            break
        else:
            break          # nie da sie dokleic, bierzemy to, co jest
    return ring if len(ring) >= 4 else None


def fetch_village_zone_overpass():
    """Zapasowo: granica wsi z Overpass API (relacja boundary=administrative)."""
    name = VILLAGE_QUERY.split(",")[0].strip()
    q = '[out:json][timeout:20];relation["boundary"="administrative"]["name"="%s"];out geom;' % name
    req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                 data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "MINKEN-zombie-game/1.0 (prywatna gra urodzinowa)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.load(r)
    best = None
    for rel in data.get("elements", []):
        ways = [[[pt["lat"], pt["lon"]] for pt in m.get("geometry", [])]
                for m in rel.get("members", []) if m.get("type") == "way" and m.get("role") in ("outer", "")]
        ring = stitch(ways)
        if ring:
            area = ring_area(ring)
            if 0.2e6 < area < 40e6 and (best is None or area > best[0]):
                best = (area, ring)
    return simplify(best[1]) if best else None


def load_saved_zone():
    try:
        with open(ZONE_FILE, encoding="utf-8") as f:
            pts = json.load(f)
        if isinstance(pts, list) and len(pts) >= 3:
            return [[float(p[0]), float(p[1])] for p in pts]
    except (OSError, ValueError, TypeError, IndexError):
        pass
    return None


def save_zone(pts):
    try:
        with open(ZONE_FILE, "w", encoding="utf-8") as f:
            json.dump(pts, f)
    except OSError:
        pass


def save_layout(g):
    """Zapisuje rozstawienie z lobby, zeby nastepna gra (np. na imprezie) zaczela z tym samym."""
    try:
        with open(LAYOUT_FILE, "w", encoding="utf-8") as f:
            json.dump({"boxes": g["boxes"], "tasks": [x["pos"] for x in g["tasks"]], "home": g["home"]}, f)
    except OSError:
        pass


def full_layout(g):
    return {"minken": 1, "zone": g["zone"], "home": g["home"], "boxes": g["boxes"],
            "tasks": [x["pos"] for x in g["tasks"]],
            "settings": {k: v for k, v in g["settings"].items() if k in LIMITS or k == "first"}}


def apply_layout(g, d):
    """Wczytuje pelny zapis (z pliku na komputerze albo z pliku od hosta). Zwraca blad albo None."""
    if not isinstance(d, dict):
        return "To nie jest plik z zapisem MINKEN."
    try:
        zone = read_points(d.get("zone"), 300) if d.get("zone") else None
        home = read_points([d.get("home")], 1)[0] if d.get("home") else None
        boxes = read_points(d.get("boxes"), MAX_BOXES) if d.get("boxes") is not None else None
        tasks = read_points(d.get("tasks"), 200) if d.get("tasks") is not None else None
    except (TypeError, ValueError, IndexError):
        return "Zapis jest uszkodzony."
    if zone is not None and len(zone) < 3:
        return "Zapis ma złą granicę."
    if home:
        g["home"] = home
    if zone:
        set_zone(g, zone, "zapis")
    if boxes is not None:
        g["boxes"], g["boxes_taken"] = boxes, {}
    if tasks is not None:
        g["tasks"] = make_tasks(tasks)
    st = d.get("settings") or {}
    for key, (lo, hi) in LIMITS.items():
        if key in st:
            try:
                g["settings"][key] = max(lo, min(hi, int(st[key])))
            except (TypeError, ValueError):
                pass
    if st.get("first") in ("host", "random"):
        g["settings"]["first"] = st["first"]
    return None


def load_layout(g):
    try:
        with open(LAYOUT_FILE, encoding="utf-8") as f:
            d = json.load(f)
        boxes = read_points(d.get("boxes"), MAX_BOXES)
        tasks = read_points(d.get("tasks"), 200)
        home = read_points([d.get("home")], 1)[0] if d.get("home") else None
    except (OSError, ValueError, TypeError, IndexError, AttributeError):
        return False
    if boxes:
        g["boxes"] = boxes
    if tasks:
        g["tasks"] = make_tasks(tasks)
    if home:
        g["home"] = home
    return True


LAST_FETCH_FAIL = [0]


def zone_problem(pts):
    """Sprawdza, czy granica wyglada na Minkowice. Zwraca opis problemu albo None, jesli jest dobrze."""
    if not pts or len(pts) < 3:
        return "za malo punktow"
    lats = [p[0] for p in pts]; lngs = [p[1] for p in pts]
    diag = dist_m([min(lats), min(lngs)], [max(lats), max(lngs)])
    if diag > 12_000:
        return "za duza (%.1f km)" % (diag / 1000)
    if diag < 300:
        return "za mala (%d m)" % diag
    if dist_m(HOME, [sum(lats) / len(lats), sum(lngs) / len(lngs)]) > 6000:
        return "daleko od mety"
    rnd = random.Random(7)
    inside = sum(in_poly([rnd.uniform(min(lats), max(lats)), rnd.uniform(min(lngs), max(lngs))], pts)
                 for _ in range(400))
    if inside < 20:
        return "dziwny ksztalt (prawie nic nie lezy w srodku)"
    return None


def village_zone(force=False):
    """Granica wsi: z pliku strefa.json, a jak go nie ma, z OpenStreetMap (i zapisuje do pliku)."""
    if not force:
        pts = load_saved_zone()
        bad = zone_problem(pts) if pts else None
        if pts and not bad:
            return pts, "plik"
        if bad:
            print("strefa.json wyglada zle (%s), pobieram granice od nowa" % bad)
        if now_ms() - LAST_FETCH_FAIL[0] < 10 * 60_000:
            return None, None     # niedawno sie nie udalo, nie kaz hostowi znowu czekac
    try:
        pts = fetch_village_zone()
    except Exception as e:  # brak internetu, timeout, zmiana API
        print("Nie udalo sie pobrac granic wsi:", e)
        pts = None
    bad = zone_problem(pts) if pts else None
    if bad:
        print("Granica z OpenStreetMap wyglada zle (%s), uzywam kola wokol mety. Narysuj granice w lobby." % bad)
        pts = None
    if not pts:
        LAST_FETCH_FAIL[0] = now_ms()
    if pts:
        save_zone(pts)
        lats = [p[0] for p in pts]; lngs = [p[1] for p in pts]
        print("Granica wsi pobrana: %d punktow, %.1f x %.1f km" % (len(pts),
              dist_m([min(lats), min(lngs)], [max(lats), min(lngs)]) / 1000,
              dist_m([min(lats), min(lngs)], [min(lats), max(lngs)]) / 1000))
        return pts, "osm"
    return None, None


def shrink_point(v, home, f, radius):
    """Punkt granicy przesuniety o czesc f drogi w strone kola wokol mety."""
    east, north = delta_m(home, v)
    r = math.hypot(east, north)
    if r < 1e-6:
        return list(v)
    target = min(r, radius)
    nr = r + (target - r) * f
    return offset(home, north * nr / r, east * nr / r)


def clip_zone(pts, home, radius):
    """Obcina granice do kola wokol mety: punkty dalej niz radius trafiaja na okrag."""
    if not pts or not radius or len(pts) < 3:
        return pts
    inner = radius * 0.7
    if all(dist_m(home, v) <= inner for v in pts):
        return pts            # cala granica i tak jest blisko mety: nic nie ruszamy
    dense = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        n = max(1, int(dist_m(a, b) / 40))
        dense += [[a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n] for k in range(n)]
    out = []
    for v in dense:
        east, north = delta_m(home, v)
        r = math.hypot(east, north)
        if r <= inner:
            out.append(list(v))
        else:   # miekko: dalekie lasy i pola sa sciagane blizej, ale ksztalt zostaje naturalny (bez luku cyrkla)
            nr = inner + (radius - inner) * math.log(1 + (r - inner) / (radius - inner))
            out.append(offset(home, north * nr / r, east * nr / r))
    return simplify(out + [out[0]], tol_m=8)


def set_zone(g, full, src):
    """Ustawia granice gry: pelna (z mapy albo pliku) zostaje w zapasie, a gra dostaje obcieta do zone_max."""
    g["zone_full"], g["zone_source"] = full, src
    if src in ("osm", "plik"):
        g["zone"] = clip_zone(full, g["home"], g["settings"].get("zone_max", 0))
    else:
        g["zone"] = full


def zone_at(g, f):
    if not g["zone"] or f <= 0:
        return g["zone"]
    return [shrink_point(v, g["home"], f, g["settings"]["final_radius"]) for v in g["zone"]]


def shrink_plan(g):
    """Czasy kurczenia: lista momentow (ms), kiedy kolejny etap jest juz w pelni zakonczony."""
    s = g["settings"]
    n = s["shrink_stages"]
    if not g["zone"] or n <= 0 or g["hunt_at"] is None:
        return []
    begin = g["hunt_at"]
    end = max(begin + n * (SHRINK_MOVE_MS + SHRINK_WARN_MS), g["end_at"] - s["final_hold"] * 1000)
    step = (end - begin) / n
    return [int(begin + step * (k + 1)) for k in range(n)]


def scan_every(g, t):
    """Co ile ms jest skan: im mniejsza strefa, tym rzadziej (latwiej kogos znalezc i bez tego)."""
    s = g["settings"]
    slow = s.get("scan_slow", 1) or 1
    return int(s["scan_survivors"] * 1000 * (1 + (slow - 1) * shrink_fraction(g, t)))


def shrink_fraction(g, t):
    if g.get("balloon"):
        t = min(t, g["balloon"]["at"])     # w czasie ucieczki balonem strefa juz sie nie kurczy
    s = g["settings"]
    if s.get("shrink_smooth", 1):
        if not g["zone"] or not s["shrink_stages"] or g["hunt_at"] is None or g["phase"] not in ("running", "ended"):
            return 0.0
        begin = g["hunt_at"]
        end = max(begin + 60_000, g["end_at"] - s["final_hold"] * 1000)
        u = min(1.0, max(0.0, (t - begin) / (end - begin)))
        return 1 - math.sqrt(1 - u)      # na poczatku bardzo powoli, pod koniec szybciej (pole maleje rowno)
    plan = shrink_plan(g)
    if not plan or g["phase"] not in ("running", "ended"):
        return 0.0
    n = len(plan)
    f = 0.0
    for k, done_at in enumerate(plan):
        start = done_at - SHRINK_MOVE_MS
        if t >= done_at:
            f = (k + 1) / n
        elif t > start:
            f = (k + (t - start) / SHRINK_MOVE_MS) / n
            break
        else:
            break
    return f


def cur_zone(g, t=None):
    return zone_at(g, shrink_fraction(g, now_ms() if t is None else t))


def load_questions():
    """Czyta pytania.txt. Pytanie w pierwszej linii, potem 2-4 odpowiedzi, dobra z gwiazdka (*)."""
    try:
        with open(QUIZ_FILE, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    out = []
    for block in text.replace("\r", "").split("\n\n"):
        lines = [l.strip() for l in block.split("\n") if l.strip() and not l.strip().startswith("#")]
        if len(lines) < 3:
            continue
        q, opts = lines[0], lines[1:5]
        good = [i for i, o in enumerate(opts) if o.startswith("*")]
        if len(good) != 1:
            continue
        if any(x["q"] == q for x in out):
            continue                       # to samo pytanie drugi raz: pomijamy
        out.append({"q": q, "opts": [o.lstrip("*").strip() for o in opts], "ok": good[0]})
    return out


def spread_points(g, n, min_m=70):
    """Rozklada n punktow po strefie, w miare rowno (zadne dwa blizej niz min_m, jesli sie da)."""
    zone = g["zone"]
    if not zone or n <= 0:
        return []
    lats = [p[0] for p in zone]; lngs = [p[1] for p in zone]
    pts = []
    tries = 0
    while len(pts) < n and tries < n * 400:
        tries += 1
        pt = [round(random.uniform(min(lats), max(lats)), 6), round(random.uniform(min(lngs), max(lngs)), 6)]
        if not in_poly(pt, zone):
            continue
        gap = min_m if tries < n * 250 else min_m / 3
        if all(dist_m(pt, q) >= gap for q in pts):
            pts.append(pt)
    return pts


def make_tasks(pts):
    return [{"pos": p, "done_by": None, "done_name": None} for p in pts]


def tasks_done(g):
    return sum(1 for x in g["tasks"] if x["done_by"])


def new_code():
    while True:
        code = "".join(random.choice(CODE_LETTERS) for _ in range(4))
        if code not in GAMES:
            return code


def clean_name(raw):
    name = " ".join(str(raw or "").split())[:14].strip()
    return name or "Gracz"


def make_player(name, bot=False):
    return {
        "id": secrets.token_hex(4),
        "token": secrets.token_hex(12),
        "name": name,
        "bot": bot,
        "role": None,        # "s" ocalaly, "z" zombie; None w lobby
        "pos": None,         # [lat, lng]
        "acc": None,
        "seen": now_ms(),
        "snap": None,        # pozycja z ostatniego skanu (to widza zombie)
        "snap_at": None,
        "infected_at": None,
        "catches": 0,
        "scream_at": 0,
        "sound_ok": False,
        "out_since": None,
        "charges": 0,        # klisze do radaru
        "box_at": {},        # numer skrzynki -> kiedy ostatnio ja otworzyl
        "quiz": None,        # pytania przy skrzynce albo zadaniu, ktore wlasnie rozwiazuje
        "task_lock": {},     # numer zadania -> do kiedy jest dla niego zablokowane
        "asked": set(),      # pytania, ktore juz dostal (zeby sie nie powtarzaly)
        "target": None,      # tylko boty
    }


def reset_player(p, role=None, charges=0):
    p.update(role=role, snap=None, snap_at=None, infected_at=None, catches=0, scream_at=0,
             out_since=None, target=None, charges=charges, box_at={}, quiz=None, asked=set(), task_lock={}, task_next=0, task_last=None)


STORY_KINDS = {"start", "hunt", "infect", "task", "box_taken", "balloon", "sos", "resume", "end", "battery", "restored"}
TRACK_EVERY_MS = 5_000   # co tyle zapisujemy, gdzie jest kazdy gracz (do powtorki na koniec)


def add_event(g, kind, **data):
    g["event_id"] += 1
    data.update({"id": g["event_id"], "type": kind})
    g["events"].append(data)
    del g["events"][:-60]
    if kind in STORY_KINDS and g.get("start_at"):   # historia gry do powtorki
        g.setdefault("story", []).append(dict(data, t=now_ms() - g["start_at"]))


def record_track(g, t):
    """Nagranie gry: co kilka sekund pozycje i role wszystkich graczy."""
    if g["phase"] != "running" or t - g.get("track_at", 0) < TRACK_EVERY_MS:
        return
    g["track_at"] = t
    g.setdefault("track", []).append([t - g["start_at"], [[p["id"], p["pos"][0], p["pos"][1], p["role"]]
                                                          for p in g["players"].values() if p["pos"] and p["role"] in ("s", "z")]])



def note_battery(g, me, body):
    """Telefon (Android) podaje poziom baterii. Przy 10% i mniej, bez ladowarki, wszyscy dostaja
    wiadomosc, ze ta osoba wraca do mety (raz; znowu dopiero, gdy podladuje ponad 15%)."""
    try:
        bat = body.get("bat")
        bat = None if bat is None else max(0, min(100, int(bat)))
    except (TypeError, ValueError):
        bat = None
    me["bat"] = bat
    if bat is None:
        return
    if body.get("chg") or bat > 15:
        me["bat_warned"] = False
    elif bat <= 10 and not me.get("bat_warned") and g["phase"] in ("running", "countdown"):
        me["bat_warned"] = True
        add_event(g, "battery", name=me["name"], bat=bat)


def by_role(g, role):
    return [p for p in g["players"].values() if p["role"] == role]


def is_online(p, t):
    return p["bot"] or t - p["seen"] < OFFLINE_MS


def snapshot_survivors(g, t):
    if g.get("balloon"):
        return
    for p in by_role(g, "s"):
        if p["pos"]:
            p["snap"] = list(p["pos"])
            p["snap_at"] = t


def infect(g, victim, by, t, signal=False):
    victim["role"] = "z"
    victim["infected_at"] = t
    victim["out_since"] = None
    victim["scream_at"] = t  # swiezy zombie nie wyje od razu
    if by:
        by["catches"] += 1
    add_event(g, "infect", who=victim["id"], name=victim["name"], signal=signal,
              by=by["id"] if by else None, byName=by["name"] if by else None, pos=victim["pos"])


def zone_center(g):
    if g["zone"]:
        return [sum(p[0] for p in g["zone"]) / len(g["zone"]),
                sum(p[1] for p in g["zone"]) / len(g["zone"])]
    host = g["players"].get(g["host"])
    if host and host["pos"]:
        return list(host["pos"])
    for p in g["players"].values():
        if p["pos"]:
            return list(p["pos"])
    return list(HOME)


def random_point(g):
    """Losowy punkt w strefie, a bez strefy w promieniu 150 m od srodka."""
    c = zone_center(g)
    zone = cur_zone(g)
    if zone:
        lats = [p[0] for p in zone]
        lngs = [p[1] for p in zone]
        for _ in range(60):
            pt = [random.uniform(min(lats), max(lats)), random.uniform(min(lngs), max(lngs))]
            if in_poly(pt, zone):
                return pt
        return list(g["home"])
    ang, r = random.uniform(0, math.tau), 150 * math.sqrt(random.random())
    return offset(c, r * math.sin(ang), r * math.cos(ang))


def move_bots(g, dt, hunting):
    surv = [p for p in by_role(g, "s") if p["pos"]]
    for b in g["players"].values():
        if not b["bot"] or not b["pos"]:
            continue
        speed = 1.5
        if b["role"] == "z":
            if not hunting:
                continue          # zombie czeka, az minie czas na ucieczke
            speed = 2.0
            # zombie-bot idzie tam, gdzie ostatnio widzial najblizszego ocalalego
            known = [(s["pos"] if dist_m(b["pos"], s["pos"]) < 40 else s["snap"]) for s in surv]
            known = [k for k in known if k]
            if known:
                b["target"] = min(known, key=lambda k: dist_m(b["pos"], k))
        if not b["target"] or dist_m(b["pos"], b["target"]) < 4:
            b["target"] = random_point(g)
        d = dist_m(b["pos"], b["target"])
        if d < 0.5:
            continue
        step = min(d, speed * dt) / d
        b["pos"] = [b["pos"][0] + (b["target"][0] - b["pos"][0]) * step,
                    b["pos"][1] + (b["target"][1] - b["pos"][1]) * step]


def tick(g, t):
    """Przesuwa zegar gry. Wolane przy kazdym zapytaniu od telefonu."""
    dt = min(3.0, max(0.0, (t - g["last_tick"]) / 1000))
    g["last_tick"] = t

    if g["phase"] == "lobby":
        for b in g["players"].values():   # boty stoja w miejscu, ale musza miec pozycje
            if b["bot"] and not b["pos"]:
                b["pos"] = random_point(g)
        return

    if g["phase"] == "countdown":
        if t < g["start_at"]:
            return
        g["phase"] = "running"
        for p in g["players"].values():
            if p["role"] == "z":
                p["infected_at"] = g["start_at"]
                p["scream_at"] = g["hunt_at"]
        g["scan"] = {"n": 0, "at": None, "next": g["hunt_at"]}
        add_event(g, "start")

    if g["phase"] != "running" or g["sos"]:
        return              # po alarmie gra stoi, nic sie nie dzieje

    s = g["settings"]
    hunting = t >= g["hunt_at"]
    if hunting and not g["hunt_said"]:
        g["hunt_said"] = True
        add_event(g, "hunt")
    move_bots(g, dt, hunting)

    # kurczenie strefy: ostrzezenie minute wczesniej, potem minuta kurczenia (tylko przy kurczeniu skokami)
    for k, done_at in enumerate([] if g["settings"].get("shrink_smooth", 1) else shrink_plan(g)):
        start = done_at - SHRINK_MOVE_MS
        if k not in g["zone_said"] and t >= start - SHRINK_WARN_MS and t < done_at:
            g["zone_said"].add(k)
            add_event(g, "zone_warn", stage=k + 1, at=start)
        if ("go", k) not in g["zone_said"] and t >= start and t < done_at:
            g["zone_said"].add(("go", k))
            add_event(g, "zone", stage=k + 1)

    record_track(g, t)

    # strefa
    zone = cur_zone(g, t)
    for p in by_role(g, "s"):
        outside = bool(zone and p["pos"] and not in_poly(p["pos"], zone))
        if outside and not p["out_since"]:
            p["out_since"] = t
        elif not outside:
            p["out_since"] = None
    # poza strefa sygnal z wiezy nie siega: po out_infect sekundach przemiana (liczone od ruszenia zombie)
    if hunting and s.get("out_infect"):
        for p in by_role(g, "s"):
            if p["out_since"] and t - max(p["out_since"], g["hunt_at"]) > s["out_infect"] * 1000:
                infect(g, p, None, t, signal=True)

    # skan ocalalych dla zombie (pierwszy w chwili, gdy zombie rusza)
    sc = g["scan"]
    if t >= sc["next"]:
        snapshot_survivors(g, t)
        sc["n"] += 1
        sc["at"] = t
        every = scan_every(g, t)
        sc["every"] = every
        while sc["next"] <= t:
            sc["next"] += every

    # utrata zasiegu: ocalaly, ktory za dlugo milczy, przepada (liczone dopiero od ruszenia zombie)
    if hunting and s["lost_infect"]:
        for p in by_role(g, "s"):
            if not p["bot"] and t - max(p["seen"], g["hunt_at"]) > s["lost_infect"] * 1000:
                infect(g, p, None, t, signal=True)

    # lapanie z udzialem botow (prawdziwi gracze klikaja "Zlapali mnie")
    if hunting:
        for z in by_role(g, "z"):
            for v in by_role(g, "s"):
                if (z["bot"] or v["bot"]) and z["pos"] and v["pos"] \
                        and is_online(z, t) and dist_m(z["pos"], v["pos"]) < BOT_CATCH_M:
                    infect(g, v, z, t)

    # ostatni czlowiek: pojawia sie balon
    surv = by_role(g, "s")
    if hunting and len(surv) == 1 and g["had_many"] and not g["balloon"]:
        spawn_balloon(g, surv[0], t)

    # balon: kto do niego dobiegnie, ten ucieka i ludzie wygrywaja
    if g["balloon"]:
        for p in surv:
            if p["pos"] and dist_m(p["pos"], g["balloon"]["pos"]) <= BALLOON_RADIUS_M:
                finish(g, "s", t, "balloon", p["name"])
                return

    # koniec gry
    if not surv:
        finish(g, "z", t)
    elif t >= g["end_at"]:
        if g["balloon"]:
            finish(g, "z", t, "balloon_gone")   # balon odlecial bez nikogo
        else:
            finish(g, "s", t, "time")


def spawn_balloon(g, last, t):
    """Zostal jeden czlowiek: balon laduje daleko od niego, w strefie. Zegar ustawia sie na czas ucieczki."""
    zone = cur_zone(g, t)
    cands = []
    for _ in range(80):
        pt = random_point(g)
        if not zone or in_poly(pt, zone):
            cands.append(pt)
    if not cands:
        cands = [list(g["home"])]
    if last["pos"]:
        far = [c for c in cands if dist_m(c, last["pos"]) >= BALLOON_MIN_M]
        pos = random.choice(far) if far else max(cands, key=lambda c: dist_m(c, last["pos"]))
    else:
        pos = random.choice(cands)
    until = t + g["settings"]["balloon_time"] * 1000
    g["balloon"] = {"pos": [round(pos[0], 6), round(pos[1], 6)], "at": t, "until": until,
                    "who": last["id"], "name": last["name"]}
    g["end_at"] = until
    add_event(g, "balloon", who=last["id"], name=last["name"], pos=g["balloon"]["pos"], until=until)


def sos_pause(g, p, t):
    """Prawdziwy alarm: gra staje u wszystkich, wszyscy dostaja ostatnia znana pozycje gracza."""
    g["sos"] = {"id": p["id"], "name": p["name"], "pos": p["pos"], "acc": p["acc"],
                "seenAt": p["seen"], "at": t}
    add_event(g, "sos", who=p["id"], name=p["name"], pos=p["pos"])


def shift_game(g, d, since):
    """Przesuwa wszystkie zegary gry o d ms (przerwa od chwili `since`): nic nie ucieka w czasie przerwy."""
    if d <= 0:
        return
    for key in ("start_at", "hunt_at", "end_at"):
        if g[key] is not None:
            g[key] += d
    if g["scan"]:
        g["scan"]["next"] += d
    if g["balloon"]:
        g["balloon"]["at"] += d
        g["balloon"]["until"] += d
    for p in g["players"].values():
        p["task_lock"] = {k: v + d for k, v in p["task_lock"].items()}
        p["scream_at"] += d
        p["box_at"] = {k: v + d for k, v in p["box_at"].items()}
        if p["quiz"]:
            p["quiz"]["until"] += d
        if p["seen"] < since:
            p["seen"] += d          # kto nie mial zasiegu przed przerwa, nie traci przez przerwe
        if p["infected_at"] is not None:
            p["infected_at"] += d
        if p["snap_at"] is not None:
            p["snap_at"] += d
        p["out_since"] = None


OUTAGE_MS = 30_000   # nikt z ludzi nie odezwal sie tyle czasu = padl internet/tunel, a nie gracze


def heal_outage(g, t):
    """Jesli przez dluzsza chwile NIKT sie nie odzywal (padl tunel, internet albo komputer spal),
    to po powrocie traktujemy ten czas jak pauze: nikt nie przemienia sie za brak zasiegu,
    a zegary gry przesuwaja sie o dlugosc awarii. Wolac PRZED zapisaniem me["seen"] i przed tick."""
    if g["phase"] not in ("running", "countdown") or g.get("sos"):
        return
    humans = [p for p in g["players"].values() if not p["bot"] and p["role"] != "x"]
    if not humans:
        return
    last = max(p["seen"] for p in humans)
    down = t - last
    if down <= OUTAGE_MS:
        return
    shift_game(g, down, last + 1)
    for p in humans:
        p["seen"] = max(p["seen"], t - 15_000)   # chwila, zeby wszyscy zdazyli sie polaczyc
    g["last_tick"] = t
    if g["phase"] == "running":
        add_event(g, "restored", down=down)


def sos_resume(g, t, by):
    """Wznowienie po alarmie: wszystkie zegary gry przesuwaja sie o czas przerwy."""
    sos = g["sos"]
    if not sos:
        return
    shift_game(g, max(0, t - sos["at"]), sos["at"])
    g["sos"] = None
    add_event(g, "resume", byName=by["name"])


# ---------------------------------------------------------------- zapis gry na dysk
# Co kilka sekund stan wszystkich gier laduje w gra-zapis.pkl. Po restarcie serwera
# (zawieszony komputer, zamkniete okno) gra wraca dokladnie tam, gdzie stanela,
# a czas, kiedy serwer lezal, liczy sie jak przerwa: nikt nie traci czasu ani nie przemienia sie.
STATE_FILE = os.path.join(HERE, "gra-zapis.pkl")
SAVE_EVERY_S = 5
MAX_RESTORE_MS = 12 * 3600 * 1000


def save_state():
    with LOCK:
        data = pickle.dumps({"saved_at": now_ms(), "games": GAMES})
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, STATE_FILE)


def load_state():
    """Wczytuje zapisane gry. Zwraca liczbe przywroconych gier."""
    try:
        with open(STATE_FILE, "rb") as f:
            data = pickle.load(f)
    except (OSError, pickle.UnpicklingError, EOFError, AttributeError, ValueError):
        return 0
    t = now_ms()
    saved = data.get("saved_at", 0)
    if t - saved > MAX_RESTORE_MS:
        return 0
    down = max(0, t - saved)
    with LOCK:
        for code, g in data.get("games", {}).items():
            g.setdefault("boxes_taken", {})
            if g["phase"] in ("running", "countdown") and not g.get("sos"):
                shift_game(g, down, saved)
                if g["phase"] == "countdown" and g["start_at"] is not None:
                    pass                     # odliczanie po prostu trwa dalej
            for p in g["players"].values():
                p["seen"] = max(p["seen"], t - 15_000)   # chwila na ponowne polaczenie
            g["last_tick"] = t
            if g["phase"] == "running":
                add_event(g, "restored", down=down)
            for k, val in DEFAULTS.items():      # gry sprzed aktualizacji dostaja nowe ustawienia z domyslnymi wartosciami
                g["settings"].setdefault(k, val)
            GAMES[code] = g
        if GAMES and not os.path.exists(LAYOUT_FILE):   # rozstawienie z gry sprzed aktualizacji
            save_layout(max(GAMES.values(), key=lambda x: x["last_tick"]))
    return len(data.get("games", {}))


def saver_loop():
    while True:
        time.sleep(SAVE_EVERY_S)
        try:
            if GAMES:
                save_state()
        except Exception as e:      # zapis nie moze wywalic serwera
            print("Nie udalo sie zapisac gry:", e)


def finish(g, winner, t, reason=None, who=None):
    g["phase"] = "ended"
    g["winner"] = winner
    g["win_reason"] = reason or ("caught" if winner == "z" else "time")
    g["win_who"] = who
    g["ended_at"] = min(t, g["end_at"])
    add_event(g, "end", winner=winner, reason=g["win_reason"])


def view(g, me, t, since):
    """To, co jeden gracz ma prawo zobaczyc."""
    phase = g["phase"]
    s = g["settings"]
    hide_roles = phase in ("lobby", "countdown")
    hunting = phase == "running" and t >= g["hunt_at"]
    players = []
    for p in g["players"].values():
        online = is_online(p, t)
        item = {
            "id": p["id"], "name": p["name"], "bot": p["bot"], "online": online,
            "gps": bool(p["pos"]), "acc": p["acc"], "soundOk": p["sound_ok"] or p["bot"],
            "bat": p.get("bat"), "akta": bool(p.get("akta")),
            "role": None if hide_roles else p["role"],
            "pos": None, "kind": None, "at": None,
        }
        if p["id"] == me["id"]:
            pass
        elif p["role"] == "x" and phase == "running":
            pass                              # prowadzacy nie jest na mapie
        elif me["role"] == "x" or phase != "running":   # prowadzacy widzi wszystkich na zywo
            item["pos"], item["kind"] = p["pos"], "live"
        elif p["role"] == me["role"]:
            item["pos"], item["kind"] = p["pos"], "live"
        elif p["role"] == "s" and hunting and g["balloon"]:
            pass                              # ucieczka balonem: zombie widza balon, nie czlowieka
        elif p["role"] == "s" and hunting:   # ja jestem zombie, on ocalaly
            if not online:
                item["pos"], item["kind"], item["at"] = p["pos"], "lost", p["seen"]
            elif p["out_since"] and t - p["out_since"] > OUT_GRACE_MS:
                item["pos"], item["kind"] = p["pos"], "out"
            else:
                item["pos"], item["kind"], item["at"] = p["snap"], "scan", p["snap_at"]
        # ocalaly nigdy nie dostaje pozycji zombie: od tego ma radar
        if phase == "ended":
            end = p["infected_at"] if p["infected_at"] else g["ended_at"]
            item["survivedMs"] = max(0, end - g["start_at"])
            item["catches"] = p["catches"]
        players.append(item)

    danger = 0.0
    out_left = None
    out_infect_left = None
    if phase == "running" and me["role"] == "s":
        if s["heartbeat_m"] and me["pos"] and hunting:
            near = [dist_m(me["pos"], z["pos"]) for z in by_role(g, "z") if z["pos"] and is_online(z, t)]
            if near and min(near) < s["heartbeat_m"]:
                danger = round(1 - min(near) / s["heartbeat_m"], 2)
        if me["out_since"]:
            out_left = max(0, OUT_GRACE_MS - (t - me["out_since"]))
            if s.get("out_infect") and g["hunt_at"] is not None:
                out_infect_left = max(0, s["out_infect"] * 1000 - (t - max(me["out_since"], g["hunt_at"])))

    zone = cur_zone(g, t) if phase in ("running", "ended") else g["zone"]
    boxes = []
    for i, b in enumerate(g["boxes"]):
        ready = me["box_at"].get(i, 0) + s["box_cd"] * 1000 if i in me["box_at"] else 0
        inside = not zone or in_poly(b, zone)
        taken = g["boxes_taken"].get(i)
        boxes.append({"pos": b, "readyAt": ready, "inZone": inside, "taken": bool(taken), "takenBy": taken})
    smooth = s.get("shrink_smooth", 1)
    plan = shrink_plan(g) if phase == "running" and not g["balloon"] and not smooth else []
    nxt = next(((k, d) for k, d in enumerate(plan) if d > t), None)
    zone_next = zone_at(g, (nxt[0] + 1) / len(plan)) if nxt else None
    frac = shrink_fraction(g, t) if phase in ("running", "ended") else 0.0
    if smooth and phase == "running" and not g["balloon"] and frac < 1:
        zone_next = zone_at(g, shrink_fraction(g, t + 10 * 60_000))   # przerywana linia: strefa za 10 minut

    return {
        "code": g["code"], "phase": phase, "now": t,
        "host": g["host"], "isHost": g["host"] == me["id"],
        "settings": s, "zone": zone, "zoneBase": g["zone"], "zoneNext": zone_next,
        "nextShrinkAt": (nxt[1] - SHRINK_MOVE_MS) if nxt else None, "zoneSource": g["zone_source"],
        "shrinkFrac": round(frac, 4),
        "home": g["home"], "quizReady": len(load_questions()),
        "boxes": boxes, "boxRadius": BOX_RADIUS_M,
        "sos": g["sos"],
        "startAt": g["start_at"], "huntAt": g["hunt_at"], "endAt": g["end_at"],
        "endedAt": g["ended_at"], "winner": g["winner"], "winReason": g["win_reason"], "winWho": g["win_who"],
        "tasks": [{"pos": x["pos"], "done": bool(x["done_by"]), "lockedUntil": me["task_lock"].get(i, 0),
                   "inZone": not zone or in_poly(x["pos"], zone)} for i, x in enumerate(g["tasks"])],
        "tasksDone": tasks_done(g), "taskRadius": TASK_RADIUS_M,
        "balloon": g["balloon"], "balloonRadius": BALLOON_RADIUS_M,
        "scan": g["scan"] if phase == "running" else None,
        "me": {
            "id": me["id"], "name": me["name"], "role": None if hide_roles else me["role"], "akta": bool(me.get("akta")),
            "pos": me["pos"], "catches": me["catches"], "infectedAt": me["infected_at"],
            "screamReadyAt": me["scream_at"] + s["scream_cd"] * 1000,
            "charges": me["charges"], "danger": danger, "outLeft": out_left, "outInfectLeft": out_infect_left,
            "taskNext": me.get("task_next", 0),
        },
        "players": players,
        "eventId": g["event_id"],
        "events": [e for e in g["events"] if e["id"] > since],
    }


def find(body):
    """Zwraca (gra, gracz) albo (None, None)."""
    g = GAMES.get(str(body.get("code", "")).upper())
    if not g:
        return None, None
    p = g["players"].get(str(body.get("pid", "")))
    if not p or p["token"] != body.get("token"):
        return g, None
    return g, p


def fail(msg, status=400):
    return jsonify({"error": msg}), status


def read_points(raw, limit):
    pts = []
    for item in (raw or [])[:limit]:
        lat, lng = float(item[0]), float(item[1])
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise ValueError
        pts.append([round(lat, 6), round(lng, 6)])
    return pts


@app.after_request
def cors(resp):
    """Frontend moze stac pod innym adresem (GitHub Pages), wiec API odpowiada kazdemu.
    Nie ma tu ciasteczek, gracza rozpoznaje token wysylany w tresci zapytania."""
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Max-Age"] = "86400"
    return resp


@app.route("/api/<path:_any>", methods=["OPTIONS"])
def preflight(_any):
    return "", 204


@app.get("/")
def index():
    return send_from_directory(FRONT, "index.html")


@app.get("/api/ping")
def api_ping():
    """Strona pyta o to co kilka sekund, zeby pokazac "Czekam na serwer" albo "Serwer dziala"."""
    return jsonify({"ok": True, "home": HOME})


@app.post("/api/create")
def api_create():
    body = request.get_json(silent=True) or {}
    with LOCK:
        t = now_ms()
        # sprzatanie gier, do ktorych nikt nie zagladal od 6 godzin
        for code in [c for c, g in GAMES.items() if t - g["last_tick"] > 6 * 3600 * 1000]:
            del GAMES[code]
        host = make_player(clean_name(body.get("name")))
        code = new_code()
        GAMES[code] = {
            "code": code, "host": host["id"], "phase": "lobby",
            "settings": dict(DEFAULTS), "zone": None, "boxes": default_boxes(), "home": list(HOME),
            "zone_source": None, "zone_said": set(), "sos": None, "tasks": [],
            "balloon": None, "had_many": False, "win_reason": None, "win_who": None,
            "boxes_taken": {},   # numer skrzynki -> kto ja oproznil (kazda skrzynka jest tylko raz)
            "players": {host["id"]: host},
            "start_at": None, "hunt_at": None, "end_at": None, "ended_at": None, "winner": None,
            "hunt_said": False, "scan": None, "events": [], "event_id": 0, "last_tick": t,
        }
        zone, src = village_zone()
        g = GAMES[code]
        has_layout = load_layout(g)     # twoje rozstawienie skrzynek, zadan i mety z poprzedniego lobby
        set_zone(g, *((zone, src) if zone else (default_zone(), "kolo")))
        if not has_layout or not g["tasks"]:
            g["tasks"] = make_tasks(spread_points(g, g["settings"]["tasks_total"]))
        return jsonify({"code": code, "pid": host["id"], "token": host["token"]})


@app.post("/api/join")
def api_join():
    body = request.get_json(silent=True) or {}
    with LOCK:
        g = GAMES.get(str(body.get("code", "")).upper().strip())
        if not g:
            return fail("Nie ma gry o takim kodzie.", 404)
        if len(g["players"]) >= MAX_PLAYERS:
            return fail("Gra jest pełna.")
        p = make_player(clean_name(body.get("name")))
        if g["phase"] in ("countdown", "running"):
            reset_player(p, "s", g["settings"]["radar_start"])   # spoznialski wchodzi jako ocalaly
        g["players"][p["id"]] = p
        add_event(g, "join", name=p["name"])
        return jsonify({"code": g["code"], "pid": p["id"], "token": p["token"]})


@app.post("/api/sync")
def api_sync():
    body = request.get_json(silent=True) or {}
    with LOCK:
        g, me = find(body)
        if not me:
            return fail("gone", 404)
        t = now_ms()
        heal_outage(g, t)
        me["seen"] = t
        pos = body.get("pos")
        if isinstance(pos, list) and len(pos) >= 2:
            try:
                lat, lng = float(pos[0]), float(pos[1])
                if -90 <= lat <= 90 and -180 <= lng <= 180:
                    me["pos"] = [round(lat, 6), round(lng, 6)]
                    me["acc"] = int(float(pos[2])) if len(pos) > 2 and pos[2] is not None else None
            except (TypeError, ValueError):
                pass
        if body.get("soundOk"):
            me["sound_ok"] = True
        note_battery(g, me, body)
        tick(g, t)
        try:
            since = int(body.get("since", 0))
        except (TypeError, ValueError):
            since = 0
        return jsonify(view(g, me, t, since))


@app.post("/api/host")
def api_host():
    """Akcje hosta: zone, boxes, settings, bots, kick, start, stop, reset."""
    body = request.get_json(silent=True) or {}
    with LOCK:
        g, me = find(body)
        if not me:
            return fail("gone", 404)
        if g["host"] != me["id"]:
            return fail("To może zrobić tylko host.", 403)
        t = now_ms()
        action = body.get("action")

        if action == "zone":
            if g["phase"] != "lobby":
                return fail("Granicę ustawia się w lobby.")
            try:
                pts = read_points(body.get("zone"), 200)
            except (TypeError, ValueError, IndexError):
                return fail("Zły punkt granicy.")
            if pts and len(pts) < 3:
                return fail("Granica potrzebuje co najmniej 3 punktów.")
            set_zone(g, pts, "host")
            if pts:
                save_zone(pts)   # nastepna gra zacznie z ta sama granica
            for b in g["players"].values():   # boty wracaja do nowej strefy
                if b["bot"]:
                    b["pos"], b["target"] = random_point(g), None

        elif action == "zone_osm":
            if g["phase"] != "lobby":
                return fail("Granicę ustawia się w lobby.")
            zone, src = village_zone(force=True)
            if not zone:
                return fail("Nie udało się pobrać granic wsi. Sprawdź internet na komputerze albo narysuj granicę sam.")
            set_zone(g, zone, src)

        elif action == "home":
            if g["phase"] != "lobby":
                return fail("Metę ustawia się w lobby.")
            try:
                pt = read_points([body.get("home")], 1)[0]
            except (TypeError, ValueError, IndexError):
                return fail("Zły punkt mety.")
            g["home"] = pt
            if g.get("zone_full") and g["zone_source"] in ("osm", "plik"):
                set_zone(g, g["zone_full"], g["zone_source"])   # obciecie liczy sie od nowej mety
            save_layout(g)

        elif action == "layout_save":
            if g["phase"] != "lobby":
                return fail("Zapisuje się w lobby.")
            data = full_layout(g)
            try:
                with open(SAVE_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=1)
            except OSError as e:
                return fail("Nie udało się zapisać na komputerze: " + str(e))
            save_layout(g)
            return jsonify({"ok": True, "saved": data})

        elif action == "layout_load":
            if g["phase"] != "lobby":
                return fail("Wczytuje się w lobby.")
            data = body.get("layout")
            if not data:
                try:
                    with open(SAVE_FILE, encoding="utf-8") as f:
                        data = json.load(f)
                except (OSError, ValueError):
                    return fail("Na komputerze nie ma jeszcze zapisu. Najpierw kliknij „Zapisz wszystko”.")
            err = apply_layout(g, data)
            if err:
                return fail(err)
            save_layout(g)
            for b in g["players"].values():   # boty wracaja do strefy
                if b["bot"]:
                    b["pos"], b["target"] = random_point(g), None

        elif action == "tasks_random":
            if g["phase"] != "lobby":
                return fail("Zadania ustawia się w lobby.")
            g["tasks"] = make_tasks(spread_points(g, g["settings"]["tasks_total"]))

        elif action == "tasks":
            if g["phase"] != "lobby":
                return fail("Zadania ustawia się w lobby.")
            try:
                g["tasks"] = make_tasks(read_points(body.get("tasks"), 200))
            except (TypeError, ValueError, IndexError):
                return fail("Zły punkt zadania.")
            save_layout(g)

        elif action == "boxes":
            if g["phase"] != "lobby":
                return fail("Skrzynki ustawia się w lobby.")
            try:
                g["boxes"] = read_points(body.get("boxes"), MAX_BOXES)
                g["boxes_taken"] = {}
            except (TypeError, ValueError, IndexError):
                return fail("Zły punkt skrzynki.")
            save_layout(g)

        elif action == "settings":
            if g["phase"] != "lobby":
                return fail("Ustawienia zmienia się w lobby.")
            new = body.get("settings") or {}
            for key, (lo, hi) in LIMITS.items():
                if key in new:
                    try:
                        g["settings"][key] = max(lo, min(hi, int(new[key])))
                    except (TypeError, ValueError):
                        return fail("Zła wartość: " + key)
            st = g["settings"]
            if st["radar_max"]:
                st["radar_start"] = min(st["radar_start"], st["radar_max"])
            st["head_start"] = min(st["head_start"], max(0, st["duration"] - 30))
            if "zone_max" in new and g.get("zone_full") and g["zone_source"] in ("osm", "plik"):
                set_zone(g, g["zone_full"], g["zone_source"])
            first = new.get("first")
            if first in ("host", "random") or first in g["players"]:
                st["first"] = first

        elif action == "bots":
            if g["phase"] != "lobby":
                return fail("Boty dodaje się w lobby.")
            try:
                want = max(0, min(MAX_BOTS, int(body.get("n", 0))))
            except (TypeError, ValueError):
                return fail("Zła liczba botów.")
            bots = [p for p in g["players"].values() if p["bot"]]
            for b in bots[want:]:
                del g["players"][b["id"]]
            for i in range(len(bots), want):
                b = make_player("Bot %d" % (i + 1), bot=True)
                b["pos"] = random_point(g)
                g["players"][b["id"]] = b

        elif action == "akta":
            pid = body.get("target")         # host daje / zabiera akta konkretnej osobie (np. nowym znajomym)
            if pid in g["players"]:
                g["players"][pid]["akta"] = not g["players"][pid].get("akta")

        elif action == "kick":
            pid = body.get("target")
            if pid in g["players"] and pid != g["host"]:
                del g["players"][pid]
                if g["settings"]["first"] == pid:
                    g["settings"]["first"] = "host"

        elif action == "start":
            if g["phase"] != "lobby":
                return fail("Gra już trwa.")
            st = g["settings"]
            watch = not st.get("host_plays", 1)          # host tylko prowadzi
            playing = [pid for pid in g["players"] if not (watch and pid == g["host"])]
            if len(playing) < 2:
                return fail("Potrzeba co najmniej 2 graczy (możesz dodać boty)."
                            + (" Ty tylko prowadzisz, więc się nie liczysz." if watch else ""))
            first = st["first"]
            if first == "host":
                if watch:   # host nie gra: pierwszym zombie jest pierwszy czlowiek, ktory dolaczyl (np. telefon hosta)
                    humans = [pid for pid in playing if not g["players"][pid]["bot"]]
                    first = humans[0] if humans else None
                else:
                    first = g["host"]
            if first not in playing:
                first = random.choice(playing)
            for p in g["players"].values():
                if p["id"] not in playing:
                    reset_player(p, "x")
                else:
                    reset_player(p, "z" if p["id"] == first else "s", st["radar_start"])
            g.update(phase="countdown", start_at=t + COUNTDOWN_MS, winner=None, ended_at=None,
                     scan=None, hunt_said=False, zone_said=set(), balloon=None, win_reason=None, win_who=None,
                     boxes_taken={}, track=[], story=[], track_at=0,
                     had_many=sum(1 for p in g["players"].values() if p["role"] == "s") >= 2)
            for x in g["tasks"]:
                x["done_by"] = x["done_name"] = None
            g["hunt_at"] = g["start_at"] + st["head_start"] * 1000
            g["end_at"] = g["start_at"] + st["duration"] * 1000

        elif action == "stop":
            g["sos"] = None
            if g["phase"] == "running":
                finish(g, "z" if not by_role(g, "s") else "s", t, "stop")
            elif g["phase"] == "countdown":
                g["phase"] = "lobby"

        elif action == "reset":
            for p in g["players"].values():
                reset_player(p)
            g.update(phase="lobby", start_at=None, hunt_at=None, end_at=None, ended_at=None,
                     winner=None, scan=None, hunt_said=False, zone_said=set(), sos=None, boxes_taken={},
                     balloon=None, win_reason=None, win_who=None)
            for x in g["tasks"]:
                x["done_by"] = x["done_name"] = None

        else:
            return fail("Nieznana akcja.")
        return jsonify({"ok": True})


AKTA_FILE = os.path.join(HERE, "akta.txt")


@app.post("/api/akta")
def api_akta():
    """Sciaga o Iwo dla nowych znajomych: linie z akta.txt (## to naglowek). Tylko dla osob, ktorym host je dal
    (przez cala gre); host moze je podejrzec w lobby."""
    body = request.get_json(silent=True) or {}
    with LOCK:
        g, me = find(body)
        if not me:
            return fail("gone", 404)
        if not me.get("akta") and not (g["host"] == me["id"] and g["phase"] == "lobby"):
            return fail("Akta dostają tylko osoby, którym da je host.")
    try:
        with open(AKTA_FILE, encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#") or l.startswith("## ")]
    except OSError:
        lines = []
    return jsonify({"lines": [l.strip() for l in lines if l.strip()]})


@app.post("/api/replay")
def api_replay():
    """Nagranie skonczonej gry: kto gdzie chodzil, kto kogo zlapal, jak kurczyla sie strefa."""
    body = request.get_json(silent=True) or {}
    with LOCK:
        g, me = find(body)
        if not me:
            return fail("gone", 404)
        if g["phase"] != "ended" or not g.get("track"):
            return fail("Powtórka będzie po końcu gry.")
        start, end = g["start_at"], g["ended_at"] or g["end_at"]
        zones = []
        for m in range(0, int((end - start) / 60_000) + 2):
            t = min(end, start + m * 60_000)
            zones.append([t - start, cur_zone(g, t)])
        return jsonify({
            "track": g["track"], "story": g.get("story", []), "zones": zones,
            "names": {p["id"]: p["name"] for p in g["players"].values()},
            "home": g["home"], "tasks": [x["pos"] for x in g["tasks"]], "boxes": g["boxes"],
            "huntAt": g["hunt_at"] - start, "length": end - start,
            "winner": g["winner"], "winReason": g["win_reason"],
        })


@app.post("/api/act")
def api_act():
    """Akcje gracza: caught (zlapali mnie), scream (ryk), radar, box (baterie)."""
    body = request.get_json(silent=True) or {}
    with LOCK:
        g, me = find(body)
        if not me:
            return fail("gone", 404)
        t = now_ms()
        heal_outage(g, t)
        tick(g, t)
        if g["phase"] != "running":
            return fail("Gra nie trwa.")
        st = g["settings"]
        action = body.get("action")

        if action == "sos":
            if not g["sos"]:
                pos = body.get("pos")
                if isinstance(pos, list) and len(pos) >= 2:
                    try:
                        me["pos"] = [round(float(pos[0]), 6), round(float(pos[1]), 6)]
                        me["seen"] = t
                    except (TypeError, ValueError):
                        pass
                sos_pause(g, me, t)
            return jsonify({"ok": True})

        if action == "sos_end":
            if not g["sos"]:
                return fail("Nie ma alarmu.")
            if me["id"] not in (g["host"], g["sos"]["id"]):
                return fail("Alarm może odwołać host albo osoba, która go włączyła.")
            sos_resume(g, t, me)
            return jsonify({"ok": True})

        if g["sos"]:
            return fail("Gra stoi z powodu alarmu.")

        if action == "caught":
            if me["role"] != "s":
                return fail("Już jesteś zombie.")
            if t < g["hunt_at"]:
                return fail("Zombie jeszcze nie ruszył.")
            # punkt dostaje najblizszy zombie, jesli jakis jest w poblizu
            near = [z for z in by_role(g, "z") if z["pos"] and me["pos"] and dist_m(z["pos"], me["pos"]) < 40]
            by = min(near, key=lambda z: dist_m(z["pos"], me["pos"])) if near else None
            infect(g, me, by, t)
            if not by_role(g, "s"):
                finish(g, "z", t)
            return jsonify({"ok": True})

        if action == "scream":
            if me["role"] != "z":
                return fail("Wyć mogą tylko zombie.")
            if t < me["scream_at"] + st["scream_cd"] * 1000:
                return fail("Ryk jeszcze się ładuje.")
            me["scream_at"] = t
            add_event(g, "scream", by=me["id"], byName=me["name"])
            return jsonify({"ok": True})

        if action == "radar":
            if me["role"] != "s":
                return fail("Radar mają tylko ocalali.")
            if me["charges"] < 1:
                return fail("Nie masz już klisz. Poszukaj skrzynki.")
            if not me["pos"]:
                return fail("Radar nie wie, gdzie jesteś. Poczekaj na GPS.")
            me["charges"] -= 1
            blips = []
            for p in g["players"].values():
                if p["id"] == me["id"] or not p["pos"] or not is_online(p, t):
                    continue
                east, north = delta_m(me["pos"], p["pos"])
                if math.hypot(east, north) <= st["radar_range"]:
                    blips.append({"t": p["role"], "pos": p["pos"], "e": round(east), "n": round(north)})
            return jsonify({"ok": True, "charges": me["charges"], "range": st["radar_range"], "blips": blips})

        if action == "quiz_start":
            if me["role"] != "s":
                return fail("Skrzynki są dla ocalałych.")
            if not me["pos"]:
                return fail("Czekam na GPS.")
            near = [(dist_m(me["pos"], b), i) for i, b in enumerate(g["boxes"])]
            near = [x for x in near if x[0] <= BOX_RADIUS_M]
            if not near:
                return fail("Podejdź bliżej skrzynki.")
            i = min(near)[1]
            zone = cur_zone(g, t)
            if zone and not in_poly(g["boxes"][i], zone):
                return fail("Ta skrzynka jest już poza strefą.")
            if i in g["boxes_taken"]:
                return fail("Tę skrzynkę ktoś już opróżnił (" + g["boxes_taken"][i] + ").")
            if i in me["box_at"] and t < me["box_at"][i] + st["box_cd"] * 1000:
                return fail("Tę skrzynkę już otwierałeś. Wróć później.")
            if st["radar_max"] and me["charges"] >= st["radar_max"]:
                return fail("Masz komplet klisz.")
            bank = load_questions()
            if not bank:
                return fail("Brak pytań. Host musi uzupełnić plik pytania.txt.")
            fresh = [q for q in bank if q["q"] not in me["asked"]]
            if len(fresh) < st["quiz_n"]:
                me["asked"] = set()
                fresh = bank
            pick = random.sample(fresh, min(st["quiz_n"], len(fresh)))
            items = []
            for q in pick:
                order = list(range(len(q["opts"])))
                random.shuffle(order)
                items.append({"q": q["q"], "opts": [q["opts"][k] for k in order], "ok": order.index(q["ok"])})
                me["asked"].add(q["q"])
            me["box_at"][i] = t
            g["boxes_taken"][i] = me["name"]      # skrzynka jest jednorazowa: otwiera ja jedna osoba
            add_event(g, "box_taken", name=me["name"], box=i, pos=g["boxes"][i])
            me["quiz"] = {"items": items, "n": 0, "got": 0, "until": t + QUIZ_TIME_MS}
            return jsonify({"ok": True, "questions": [{"q": x["q"], "opts": x["opts"]} for x in items]})

        if action == "task_start":
            if me["role"] != "s":
                return fail("Zadania są dla ludzi.")
            if not me["pos"]:
                return fail("Czekam na GPS.")
            near = [(dist_m(me["pos"], x["pos"]), i) for i, x in enumerate(g["tasks"]) if not x["done_by"]]
            near = [n for n in near if n[0] <= TASK_RADIUS_M]
            if not near:
                return fail("Podejdź bliżej punktu z zadaniem.")
            i = min(near)[1]
            zone = cur_zone(g, t)
            if zone and not in_poly(g["tasks"][i]["pos"], zone):
                return fail("To zadanie jest już poza strefą.")
            if t < me["task_lock"].get(i, 0):
                return fail("Ten punkt jest dla ciebie jeszcze zablokowany.")
            wait = me.get("task_next", 0) - t
            if wait > 0:
                return fail("Nadajnik się ładuje. Następne zadanie możesz zrobić za %d s." % (wait // 1000 + 1))
            last = me.get("task_last")
            if last and st.get("task_gap") and dist_m(last, g["tasks"][i]["pos"]) < st["task_gap"]:
                return fail("Ten punkt jest za blisko poprzedniego zadania. Idź do innego, dalej niż %d m." % st["task_gap"])
            bank = load_questions()
            if not bank:
                return fail("Brak pytań. Host musi uzupełnić plik pytania.txt.")
            fresh = [q for q in bank if q["q"] not in me["asked"]]
            if not fresh:
                me["asked"] = set()
                fresh = bank
            q = random.choice(fresh)
            me["asked"].add(q["q"])
            order = list(range(len(q["opts"])))
            random.shuffle(order)
            item = {"q": q["q"], "opts": [q["opts"][k] for k in order], "ok": order.index(q["ok"])}
            me["quiz"] = {"items": [item], "n": 0, "got": 0, "until": t + QUIZ_TIME_MS, "task": i}
            return jsonify({"ok": True, "task": True, "questions": [{"q": item["q"], "opts": item["opts"]}]})

        if action == "quiz_answer":
            qz = me["quiz"]
            if me["role"] != "s" or not qz:
                return fail("Nie masz otwartej skrzynki.")
            if t > qz["until"]:
                me["quiz"] = None
                return fail("Skrzynka się zatrzasnęła. Za długo.")
            try:
                n, choice = int(body.get("n")), int(body.get("choice"))
            except (TypeError, ValueError):
                return fail("Zła odpowiedź.")
            if n != qz["n"] or n >= len(qz["items"]):
                return fail("To pytanie już było.")
            item = qz["items"][n]
            good = choice == item["ok"]
            if "task" in qz:
                i = qz["task"]
                me["quiz"] = None
                task = g["tasks"][i]
                me["task_next"] = t + st.get("task_cd", 0) * 1000   # przerwa po kazdej odpowiedzi
                if good:
                    me["task_last"] = task["pos"]
                already = bool(good and task["done_by"])
                if good and not task["done_by"]:
                    task["done_by"], task["done_name"] = me["id"], me["name"]
                    done_n = tasks_done(g)
                    add_event(g, "task", name=me["name"], done=done_n, goal=st["tasks_goal"], idx=i)
                    if st["tasks_goal"] and done_n >= st["tasks_goal"]:
                        finish(g, "s", t, "tasks")
                elif not good:
                    me["task_lock"][i] = t + st["task_lock"] * 1000
                return jsonify({"ok": True, "task": True, "correct": good, "already": already, "right": item["ok"],
                                "charges": me["charges"], "done": True, "got": 1 if good else 0,
                                "tasksDone": tasks_done(g), "goal": st["tasks_goal"]})
            if good and (not st["radar_max"] or me["charges"] < st["radar_max"]):
                me["charges"] += 1
                qz["got"] += 1
            qz["n"] += 1
            done = qz["n"] >= len(qz["items"])
            got = qz["got"]
            if done:
                me["quiz"] = None
            return jsonify({"ok": True, "correct": good, "right": item["ok"], "charges": me["charges"],
                            "done": done, "got": got})

        return fail("Nieznana akcja.")


if __name__ == "__main__":
    n = load_state()
    if n:
        print("Przywrocono zapisane gry: %d (czas przerwy nie liczy sie do gry)" % n)
    threading.Thread(target=saver_loop, daemon=True).start()
    port = int(os.environ.get("PORT", "8029"))
    print("MINKEN: http://localhost:%d" % port)
    app.run(host="0.0.0.0", port=port, threaded=True)
