# -*- coding: utf-8 -*-
"""
PROJET 01 - Bénin : export d'une carte interactive pour GitHub (GeoJSON)
Auteur : Akpéné Louange Roche KPOKPO

GitHub affiche les fichiers .geojson comme une carte interactive (zoom, clic sur une commune).
Ce script produit 04_CARTES/communes_densite_2013.geojson :
  - limites communales IGN (UTM 31N) + population RGPH4 2013 (base_communes.xlsx), jointure par code commune ;
  - superficie calculée en UTM 31N (comme dans PostGIS), densité ;
  - géométries simplifiées (100 m) puis converties en WGS84 (EPSG:4326), seul système lu par GitHub ;
  - couleurs des 5 classes de densité (mêmes classes que la carte QGIS), au format "simplestyle" de GitHub.

Lancement (sans ouvrir QGIS), depuis un terminal PowerShell :
  $env:PYTHONNOUSERSITE = "1"   # évite un conflit avec un autre NumPy installé pour l'utilisateur
  & "C:\\Program Files\\QGIS 3.40.11\\bin\\python-qgis-ltr.bat" 03_export_geojson_github.py
"""
import json
import os
from osgeo import ogr, osr

ogr.UseExceptions()
osr.UseExceptions()

ICI = os.path.dirname(os.path.abspath(__file__))
PROJET = os.path.abspath(os.path.join(ICI, "..", ".."))
COMMUNES = os.path.join(PROJET, "01_DONNEES_BRUTES", "communes-poles-developpement-territorial-utm31n.geojson")
POPULATION = os.path.join(PROJET, "02_DONNEES_TRAITEES", "base_communes.xlsx")
SORTIE = os.path.join(PROJET, "04_CARTES", "communes_densite_2013.geojson")

# Classes de densité (hab./km²) et couleurs (jaune -> rouge foncé)
CLASSES = [(40, "moins de 40", "#FFFFB2"), (75, "40 à 75", "#FECC5C"), (250, "75 à 250", "#FD8D3C"),
           (500, "250 à 500", "#F03B20"), (float("inf"), "plus de 500", "#BD0026")]


def code4(valeur):
    """'101', 101 ou '0101' -> '0101' (le code commune est un texte sur 4 caractères)."""
    return str(valeur).split(".")[0].strip().zfill(4)


# --- 1. Population 2013 (feuille POP_2013) ---
os.environ["OGR_XLSX_HEADERS"] = "FORCE"
classeur = ogr.Open(POPULATION)
feuille = classeur.GetLayerByName("POP_2013")
population = {}
for ligne in feuille:
    if ligne.GetField("code_com") is None:
        continue
    population[code4(ligne.GetField("code_com"))] = {
        "total": int(ligne.GetField("pop2013_total")),
        "hommes": int(ligne.GetField("pop2013_hommes")),
        "femmes": int(ligne.GetField("pop2013_femmes")),
    }
print("Communes avec population :", len(population))

# --- 2. Limites communales + jointure par code commune ---
source = ogr.Open(COMMUNES)
couche = source.GetLayer(0)
srs_utm = couche.GetSpatialRef()
srs_wgs84 = osr.SpatialReference()
srs_wgs84.ImportFromEPSG(4326)
srs_wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)  # longitude, latitude
srs_utm.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
vers_wgs84 = osr.CoordinateTransformation(srs_utm, srs_wgs84)

entites, sans_population = [], []
par_pole = {}
for commune in couche:
    code = code4(commune.GetField("code_com"))
    pop = population.get(code)
    if pop is None:
        sans_population.append(code)
        continue
    geom = commune.GetGeometryRef().Clone()
    geom.FlattenTo2D()
    superficie_km2 = geom.GetArea() / 1e6          # calcul en UTM 31N (mètres)
    densite = pop["total"] / superficie_km2
    libelle, couleur = next((l, c) for seuil, l, c in CLASSES if densite < seuil)

    pole = commune.GetField("pdt")
    agg = par_pole.setdefault(pole, [0, 0.0])
    agg[0] += pop["total"]
    agg[1] += superficie_km2

    simple = geom.SimplifyPreserveTopology(100)    # 100 m : fichier plus léger
    simple.Transform(vers_wgs84)
    entites.append({
        "type": "Feature",
        "properties": {
            "commune": commune.GetField("nom_com"),
            "departement": commune.GetField("nom_dep"),
            "pole": pole,
            "population_2013": pop["total"],
            "hommes_2013": pop["hommes"],
            "femmes_2013": pop["femmes"],
            "superficie_km2": round(superficie_km2, 1),
            "densite_hab_km2": round(densite, 1),
            "classe_densite": libelle,
            "code_commune": code,
            # style lu par GitHub
            "fill": couleur, "fill-opacity": 0.85,
            "stroke": "#555555", "stroke-width": 0.6, "stroke-opacity": 1,
        },
        "geometry": json.loads(simple.ExportToJson(["COORDINATE_PRECISION=5"])),
    })

if sans_population:
    print("ATTENTION, communes sans population :", sans_population)

collection = {"type": "FeatureCollection", "features": entites}
with open(SORTIE, "w", encoding="utf-8") as f:
    json.dump(collection, f, ensure_ascii=False, separators=(",", ":"))

# --- 3. Contrôle : on doit retrouver les chiffres de PostGIS ---
pop_tot = sum(v[0] for v in par_pole.values())
sup_tot = sum(v[1] for v in par_pole.values())
print(f"\nCommunes exportées : {len(entites)} | population totale : {pop_tot:,}".replace(",", " "))
print(f"{'Pôle':40} {'% pop':>7} {'% terr':>7} {'densité':>9}")
for pole, (p, s) in sorted(par_pole.items(), key=lambda x: -x[1][0]):
    print(f"{pole:40} {100 * p / pop_tot:7.1f} {100 * s / sup_tot:7.1f} {p / s:9.1f}")
print(f"\nFichier : {SORTIE} ({os.path.getsize(SORTIE) / 1024:,.0f} Ko)".replace(",", " "))
