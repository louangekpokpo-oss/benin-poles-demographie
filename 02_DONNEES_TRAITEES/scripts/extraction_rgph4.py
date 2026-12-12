# -*- coding: utf-8 -*-
"""
PROJET 01 - Bénin : extraction automatique de la population par commune depuis les PDF du RGPH4
Auteurs : Akpéné Louange Roche KPOKPO, avec l'assistance de Claude (IA)

Contexte
--------
L'extraction a d'abord été faite dans Power BI (Power Query) pour l'Alibori et l'Atacora
(voir 05_ANALYSES/extraction_RGPH4.pbix). Mais les 12 plaquettes départementales n'ont pas toutes
la même mise en page (l'Atlantique, par exemple, a une structure différente) : il aurait fallu
adapter la requête PDF par PDF. Ce script automatise donc l'extraction pour les 12 départements.

Méthode
-------
1. Lecture de la page 1 de chaque plaquette avec pdftotext (Poppler).
2. Dans le tableau, chaque ligne contient : nom, puis 6 nombres
   (2013 : total, hommes, femmes ; 2002 : total, hommes, femmes), puis un taux.
   Les milliers sont séparés par des espaces ("1 234 567"), donc on ne sait pas d'avance où finit
   chaque nombre. Le script essaie tous les découpages et garde le seul qui respecte
   total = hommes + femmes pour 2013 ET pour 2002.
3. Jointure avec la liste des communes (base_communes.xlsx) par nom normalisé
   (sans accents ni tirets), avec correction des orthographes différentes.
4. Contrôles : somme des communes = ligne du département, et total national.

Utilisation
-----------
  python extraction_rgph4.py <dossier 01_DONNEES_BRUTES> <base_communes.xlsx> <sortie.json>
Prérequis : pdftotext (Poppler) dans le PATH.
"""
import difflib
import glob
import json
import os
import re
import subprocess
import sys
import unicodedata
import zipfile

DOSSIER_PDF, CLASSEUR, SORTIE = sys.argv[1], sys.argv[2], sys.argv[3]

# Totaux officiels attendus (Bénin)
ATTENDU_2013 = (10008749, 4887820, 5120929)
ATTENDU_2002 = (6769914, 3284119, 3485795)

# Noms écrits différemment dans le PDF et dans la liste IGN
ALIAS = {"pehunco": "ouassapehunco"}


def normaliser(texte):
    """'Sèmè-Podji' -> 'semepodji' : sans accents, sans espaces ni tirets, en minuscules."""
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", texte)


def decoupages(morceaux, k):
    """Toutes les façons de regrouper des morceaux de chiffres en k nombres.
    Un nombre = un premier morceau de 1 à 3 chiffres, puis des groupes de 3 chiffres."""
    n = len(morceaux)

    def suite(i, reste):
        if reste == 0:
            if i == n:
                yield []
            return
        for j in range(i + 1, n + 1):
            groupe = morceaux[i:j]
            if not (1 <= len(groupe[0]) <= 3) or any(len(g) != 3 for g in groupe[1:]):
                continue
            if len(groupe) > 1 and groupe[0].startswith("0"):
                continue
            for fin in suite(j, reste - 1):
                yield [int("".join(groupe))] + fin

    yield from suite(0, k)


def lire_ligne(ligne):
    """Renvoie (nom, [6 nombres]) ; 'AMBIGU' si plusieurs découpages sont possibles ; None si ce n'est pas une ligne de données."""
    m = re.match(r"^(.*?[A-Za-zÀ-ÿ'\)])\s+([\d ]+?)\s+(-?\d+, ?\d+)", ligne)
    if not m:
        return None
    nom, morceaux = m.group(1).strip(), m.group(2).split()
    if not all(t.isdigit() for t in morceaux):
        return None
    solutions = [d for d in decoupages(morceaux, 6)
                 if d[0] == d[1] + d[2] and d[3] == d[4] + d[5]]   # total = hommes + femmes
    if len(solutions) != 1:
        return ("AMBIGU", nom, morceaux, solutions)
    return (nom, solutions[0])


def lire_communes(chemin_xlsx):
    """Lit la liste des communes (feuille POP_2013, colonnes A à D) sans bibliothèque externe."""
    z = zipfile.ZipFile(chemin_xlsx)
    textes = ["".join(re.findall(r"<t[^>]*>([^<]*)</t>", s))
              for s in re.findall(r"<si>.*?</si>", z.read("xl/sharedStrings.xml").decode("utf-8"), re.S)]
    classeur = z.read("xl/workbook.xml").decode()
    feuilles = re.findall(r'<sheet name="([^"]+)"[^>]*r:id="([^"]+)"', classeur)
    liens_xml = z.read("xl/_rels/workbook.xml.rels").decode()
    liens = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', liens_xml))
    liens.update({a: b for b, a in re.findall(r'Target="([^"]+)"[^>]*Id="([^"]+)"', liens_xml)})
    cible = "xl/" + liens[[r for n, r in feuilles if n == "POP_2013"][0]].lstrip("/").replace("xl/", "")
    xml = z.read(cible).decode("utf-8")

    lignes = []
    for ligne in re.findall(r"<row [^>]*>(.*?)</row>", xml, re.S):
        cellules = {}
        for col, attributs, contenu in re.findall(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', ligne, re.S):
            v = re.search(r"<v>(.*?)</v>", contenu or "")
            texte_direct = re.search(r"<t[^>]*>(.*?)</t>", contenu or "")
            if 't="s"' in attributs and v:
                cellules[col] = textes[int(v.group(1))]
            elif texte_direct:
                cellules[col] = texte_direct.group(1)
            elif v:
                cellules[col] = v.group(1)
        lignes.append(cellules)
    return [{"code_com": c["A"], "nom_com": c["B"], "code_dep": c["C"], "nom_dep": c["D"]}
            for c in lignes[1:]]   # la ligne 1 contient les en-têtes


communes = lire_communes(CLASSEUR)
resultats, problemes, controles_dep = {}, [], []

for pdf in sorted(glob.glob(os.path.join(DOSSIER_PDF, "RGPH4_Plaquette*.pdf"))):
    texte = subprocess.run(["pdftotext", "-enc", "UTF-8", "-raw", "-f", "1", "-l", "1", pdf, "-"],
                           capture_output=True).stdout.decode("utf-8")
    lignes = texte.splitlines()
    try:
        debut = next(i for i, l in enumerate(lignes) if l.startswith("Total Masculin"))
    except StopIteration:
        problemes.append(("tableau introuvable", pdf))
        continue

    donnees = []
    for ligne in lignes[debut + 1:]:
        if re.match(r"^\d- ", ligne):        # fin du tableau
            break
        lu = lire_ligne(ligne)
        if lu is None:
            continue
        if lu[0] == "AMBIGU":
            problemes.append(("ambigu", os.path.basename(pdf), lu[1:]))
            continue
        donnees.append(lu)

    benin, departement, lignes_communes = donnees[0], donnees[1], donnees[2:]
    nom_dep = departement[0]
    # Littoral : le tableau détaille les arrondissements ; la commune unique (Cotonou) = ligne du département
    if normaliser(nom_dep) == "littoral":
        lignes_communes = [("Cotonou", departement[1])]

    sommes = [sum(c[1][i] for c in lignes_communes) for i in range(6)]
    controles_dep.append((nom_dep, departement[1], sommes, sommes == departement[1], len(lignes_communes)))

    candidates = [c for c in communes if normaliser(c["nom_dep"]) == normaliser(nom_dep)]
    for nom, valeurs in lignes_communes:
        cle = ALIAS.get(normaliser(nom), normaliser(nom))
        trouve = [c for c in candidates if normaliser(c["nom_com"]) == cle]
        if not trouve:   # orthographe proche (ex. Djakotomey / Djakotomè)
            proche = difflib.get_close_matches(cle, [normaliser(c["nom_com"]) for c in candidates], n=1, cutoff=0.6)
            trouve = [c for c in candidates if proche and normaliser(c["nom_com"]) == proche[0]]
            if trouve:
                problemes.append(("orthographe rapprochée", nom, trouve[0]["nom_com"]))
        if len(trouve) != 1:
            problemes.append(("commune non trouvée", nom, nom_dep))
            continue
        code = trouve[0]["code_com"]
        if code in resultats:
            problemes.append(("doublon", nom, code))
        resultats[code] = {"pdf_name": nom, "vals": valeurs, "dep": nom_dep, "src": os.path.basename(pdf)}

# --- Bilan et contrôles ---
manquantes = [c for c in communes if c["code_com"] not in resultats]
totaux = [sum(r["vals"][i] for r in resultats.values()) for i in range(6)]
print("Communes extraites :", len(resultats), "/", len(communes))
print("Communes manquantes :", [(c["code_com"], c["nom_com"]) for c in manquantes])
print("Points à vérifier :", problemes)
for nom, attendu, obtenu, ok, nb in controles_dep:
    print("Département", nom, ":", "OK" if ok else "ÉCART", f"({nb} communes)", "" if ok else (attendu, obtenu))
print("Total 2013 :", tuple(totaux[:3]), "attendu", ATTENDU_2013, "->", "OK" if tuple(totaux[:3]) == ATTENDU_2013 else "ÉCART")
print("Total 2002 :", tuple(totaux[3:]), "attendu", ATTENDU_2002, "->", "OK" if tuple(totaux[3:]) == ATTENDU_2002 else "ÉCART (voir le Mono)")

with open(SORTIE, "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=1)
