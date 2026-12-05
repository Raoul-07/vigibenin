"""Convertit les communes geoBoundaries (BEN ADM2, domaine public) en tracés SVG légers.

Usage : python3 -I web/donnees/geojson_vers_carte.py geoBoundaries-BEN-ADM2_simplified.geojson web/donnees/communes.json
Source : https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbOpen/BEN/ADM2/geoBoundaries-BEN-ADM2_simplified.geojson
"""
import json
import math
import re
import sys
import unicodedata

LARGEUR = 300.0
TOLERANCE = 0.45  # Douglas-Peucker, en unités du viewBox

# Orthographe française usuelle (geoBoundaries n'a pas les accents).
NOMS = {
    "Adja-Ouere": "Adja-Ouèrè", "Aguegues": "Aguégués", "Akpo-Misserete": "Akpro-Missérété",
    "Aplahoue": "Aplahoué", "Athieme": "Athiémé", "Bante": "Bantè", "Bembereke": "Bembèrèkè",
    "Boukombe": "Boukoumbé", "Come": "Comè", "Cove": "Covè", "Dassa-Zoume": "Dassa-Zoumè",
    "Glazoue": "Glazoué", "Houeyogbe": "Houéyogbé", "Kalale": "Kalalé", "Kerou": "Kérou",
    "Ketou": "Kétou", "Klouekanme": "Klouékanmè", "Kouande": "Kouandé", "Kpomasse": "Kpomassè",
    "Materi": "Matéri", "N'dali": "N'Dali", "Ouake": "Ouaké", "Ouesse": "Ouèssè",
    "Perere": "Pèrèrè", "Pobe": "Pobè", "Sakete": "Sakété", "Save": "Savè", "Segbana": "Ségbana",
    "Seme-Kpodji": "Sèmè-Podji", "Sinende": "Sinendé", "Tanguieta": "Tanguiéta", "Ze": "Zè",
}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def dp(points, tol):
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norme = math.hypot(dx, dy) or 1e-9
    idx, dmax = 0, 0.0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norme
        if d > dmax:
            idx, dmax = i, d
    if dmax <= tol:
        return [points[0], points[-1]]
    return dp(points[: idx + 1], tol)[:-1] + dp(points[idx:], tol)


def anneaux(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [poly[0] for poly in geom["coordinates"]]


def centroide(pts):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    if abs(a) < 1e-9:
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    return cx / (3 * a), cy / (3 * a)


def main(entree, sortie):
    feats = json.load(open(entree, encoding="utf-8"))["features"]
    tous = [pt for f in feats for r in anneaux(f["geometry"]) for pt in r]
    lon0, lon1 = min(p[0] for p in tous), max(p[0] for p in tous)
    lat0, lat1 = min(p[1] for p in tous), max(p[1] for p in tous)
    kx = math.cos(math.radians((lat0 + lat1) / 2))
    echelle = LARGEUR / ((lon1 - lon0) * kx)
    hauteur = (lat1 - lat0) * echelle

    def proj(p):
        return ((p[0] - lon0) * kx * echelle, (lat1 - p[1]) * echelle)

    communes = []
    for f in feats:
        nom_brut = f["properties"]["shapeName"]
        morceaux, plus_grand = [], []
        for r in anneaux(f["geometry"]):
            brut = [proj(p) for p in r]
            # Anneau fermé : premier point = dernier. On le coupe en deux pour Douglas-Peucker.
            m = len(brut) // 2
            pts = dp(brut[: m + 1], TOLERANCE)[:-1] + dp(brut[m:], TOLERANCE)
            if len(pts) < 4:
                continue
            if len(pts) > len(plus_grand):
                plus_grand = pts
            morceaux.append("M" + "L".join("%.1f,%.1f" % p for p in pts[:-1]) + "Z")
        cx, cy = centroide(plus_grand[:-1])
        communes.append({
            "id": slug(nom_brut),
            "nom": NOMS.get(nom_brut, nom_brut),
            "d": "".join(morceaux),
            "cx": round(cx, 1),
            "cy": round(cy, 1),
        })

    communes.sort(key=lambda c: c["nom"])
    json.dump({
        "_source": "geoBoundaries gbOpen BEN ADM2 (Map Maker Ltd., Stanford Earthworks), domaine public. Tracés simplifiés.",
        "viewBox": "0 0 %d %d" % (round(LARGEUR), math.ceil(hauteur)),
        "communes": communes,
    }, open(sortie, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
