"""Fabrique web/donnees/globe.json : le globe de la scène d'accueil, déjà projeté.

    python3 web/donnees/globe.py chemin/ne_110m_land.geojson chemin/ne_110m_admin_0_countries.geojson

Source : Natural Earth 1:110m (domaine public), https://www.naturalearthdata.com
Projection orthographique centrée sur l'Afrique de l'Ouest. Les points de l'autre face du globe
sont ramenés sur le bord. Tracés simplifiés (Douglas-Peucker), coordonnées arrondies : quelques Ko.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

LON0, LAT0 = 4.0, 14.0     # centre de la vue
R = 200.0                  # rayon, en unités du viewBox
TOLERANCE = 0.7            # simplification, en unités du viewBox


def projeter(lon: float, lat: float) -> tuple[float, float, bool]:
    l, p = math.radians(lon - LON0), math.radians(lat)
    p0 = math.radians(LAT0)
    cosc = math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(l)
    x = R * math.cos(p) * math.sin(l)
    y = -R * (math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(l))
    if cosc < 0:  # face cachée : on ramène le point sur le bord
        n = math.hypot(x, y) or 1.0
        x, y = x / n * R, y / n * R
    return x, y, cosc >= 0


def simplifier(pts: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay
    long = math.hypot(dx, dy)
    i_max, d_max = 0, -1.0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        if long < 1e-9:  # anneau fermé : premier et dernier points confondus
            d = math.hypot(px - ax, py - ay)
        else:
            d = abs(dy * px - dx * py + bx * ay - by * ax) / long
        if d > d_max:
            i_max, d_max = i, d
    if d_max <= tol:
        return [pts[0], pts[-1]]
    return simplifier(pts[: i_max + 1], tol)[:-1] + simplifier(pts[i_max:], tol)


def anneaux(geometrie: dict):
    if geometrie["type"] == "Polygon":
        yield from geometrie["coordinates"]
    elif geometrie["type"] == "MultiPolygon":
        for poly in geometrie["coordinates"]:
            yield from poly


def chemin(geometries, tol: float = TOLERANCE) -> str:
    morceaux = []
    for g in geometries:
        for anneau in anneaux(g):
            proj = [projeter(lon, lat) for lon, lat in anneau]
            if not any(visible for _, _, visible in proj):
                continue
            pts = simplifier([(x, y) for x, y, _ in proj], tol)
            if len(pts) < 3:
                continue
            morceaux.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return "".join(morceaux)


def graticule() -> str:
    """Méridiens et parallèles tous les 20°, seulement sur la face visible."""
    lignes = []
    tracer = []
    for lon in range(-180, 180, 20):
        tracer.append([(lon, lat) for lat in range(-90, 91, 3)])
    for lat in range(-60, 61, 20):
        tracer.append([(lon, lat) for lon in range(-180, 181, 3)])
    for ligne in tracer:
        segment = []
        for lon, lat in ligne:
            x, y, visible = projeter(lon, lat)
            if visible:
                segment.append((x, y))
            elif segment:
                lignes.append(segment)
                segment = []
        if segment:
            lignes.append(segment)
    return "".join("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in simplifier(s, 1.0)) for s in lignes if len(s) > 1)


def main() -> None:
    terres, pays = (json.loads(Path(f).read_text(encoding="utf-8")) for f in sys.argv[1:3])
    benin = [f["geometry"] for f in pays["features"] if f["properties"].get("ADM0_A3") == "BEN"]
    assert benin, "Bénin introuvable dans le fichier des pays"
    lons = [lon for g in benin for a in anneaux(g) for lon, _ in a]
    lats = [lat for g in benin for a in anneaux(g) for _, lat in a]
    cx, cy, _ = projeter((min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2)
    sortie = {
        "_source": "Natural Earth 1:110m (domaine public). Fabriqué par web/donnees/globe.py.",
        "r": R,
        "terres": chemin(f["geometry"] for f in terres["features"]),
        "benin": chemin(benin, 0.2),
        "benin_centre": [round(cx, 1), round(cy, 1)],
        "graticule": graticule(),
    }
    cible = Path(__file__).with_name("globe.json")
    cible.write_text(json.dumps(sortie, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{cible} : {cible.stat().st_size / 1024:.1f} Ko, centre du Bénin {sortie['benin_centre']}")


if __name__ == "__main__":
    main()
