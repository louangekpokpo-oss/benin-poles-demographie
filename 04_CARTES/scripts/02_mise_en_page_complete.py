# -*- coding: utf-8 -*-
"""
PROJET 01 - Bénin : mise en page complète de la carte de densité (PyQGIS)
Auteur : Akpéné Louange Roche KPOKPO

A lancer dans QGIS (projet RS1.qgz ouvert) :
  Extensions > Console Python > Afficher l'éditeur > Ouvrir ce fichier > Exécuter (triangle vert).

Le script NE TOUCHE PAS à votre mise en page manuelle : il en crée une nouvelle,
"Carte densite (script)", puis exporte une image PNG 300 dpi dans 04_CARTES.

Il modifie aussi le style des couches (pour les deux mises en page) :
  - communes_pop : opacité 100 %, classes arrondies (moins de 40 ... plus de 500)
  - poles        : étiquettes sans "Pôle", gris foncé, gras, tampon blanc, lignes d'appel

Chaque étape est écrite dans scripts/journal_script.txt. Si une étape échoue,
le script note l'erreur et passe à la suivante.
"""
import os
import traceback
from qgis.core import (
    Qgis, QgsProject, QgsPrintLayout, QgsLayoutItemPage, QgsLayoutItemMap, QgsLayoutItemMapGrid,
    QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemScaleBar, QgsLayoutItemPicture,
    QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize, QgsLayoutMeasurement, QgsLayoutExporter,
    QgsUnitTypes, QgsRectangle, QgsCoordinateReferenceSystem, QgsTextFormat, QgsLegendStyle,
    QgsFillSymbol, QgsPalLayerSettings, QgsVectorLayerSimpleLabeling, QgsSimpleLineCallout,
    QgsProperty, QgsApplication, QgsScaleBarSettings, QgsGraduatedSymbolRenderer, QgsRendererRange,
    QgsMapLayerLegendUtils,
)
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import Qt
from qgis.utils import iface

projet = QgsProject.instance()

# ---------------------------------------------------------------------
# Journal : chaque étape est écrite dans un fichier
# ---------------------------------------------------------------------
JOURNAL = os.path.join(projet.homePath(), "scripts", "journal_script.txt")
open(JOURNAL, "w", encoding="utf-8").close()


def journal(*parties):
    message = " ".join(str(p) for p in parties)
    print(message)
    with open(JOURNAL, "a", encoding="utf-8") as fichier:
        fichier.write(message + "\n")


def erreur(etape):
    journal("   !! ERREUR dans l'étape", etape, "(on continue) :")
    journal(traceback.format_exc())


# ---------------------------------------------------------------------
# Compatibilité entre versions de QGIS : on essaie d'abord le nom récent,
# puis l'ancien nom.
# ---------------------------------------------------------------------
def enum(*candidats):
    for nom in candidats:
        try:
            return eval(nom)
        except AttributeError:
            continue
    raise AttributeError("Introuvable : " + " / ".join(candidats))


MM = enum("Qgis.LayoutUnit.Millimeters", "QgsUnitTypes.LayoutMillimeters")
MM_RENDU = enum("Qgis.RenderUnit.Millimeters", "QgsUnitTypes.RenderMillimeters")
KM = enum("Qgis.DistanceUnit.Kilometers", "QgsUnitTypes.DistanceKilometers")
SUR_POINT = enum("Qgis.LabelPlacement.OverPoint", "QgsPalLayerSettings.OverPoint")
PROP_DECALAGE = enum("QgsPalLayerSettings.Property.OffsetXY", "QgsPalLayerSettings.OffsetXY")
PORTRAIT = enum("QgsLayoutItemPage.Orientation.Portrait", "QgsLayoutItemPage.Portrait")
RECTANGLE = enum("QgsLayoutItemShape.Shape.Rectangle", "QgsLayoutItemShape.Rectangle")
SUCCES = enum("QgsLayoutExporter.ExportResult.Success", "QgsLayoutExporter.Success")

POLICE = "Segoe UI"
journal("Début du script - QGIS", Qgis.QGIS_VERSION)

communes = projet.mapLayersByName("communes_pop")[0]
poles = projet.mapLayersByName("poles")[0]


def nombre_fr(valeur, decimales=1):
    """1605.6 -> '1 606' ; 19.8 -> '19,8' (format français)."""
    texte = f"{float(valeur):,.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",")


# =====================================================================
# 1. STYLE DES COUCHES
# =====================================================================
journal("-> étape 1a : couleurs des communes")
try:
    communes.setOpacity(1.0)
    rendu = communes.renderer()
    if isinstance(rendu, QgsGraduatedSymbolRenderer):
        # On garde la liste dans une variable : sinon les symboles sont détruits trop tôt (plantage)
        plages = rendu.ranges()
        couleurs = [p.symbol().color() for p in plages]
        classes = [(0, 40, "moins de 40"), (40, 75, "40 à 75"), (75, 250, "75 à 250"),
                   (250, 500, "250 à 500"), (500, 100000, "plus de 500")]
        nouvelles = []
        for i, (bas, haut, libelle) in enumerate(classes):
            symbole = QgsFillSymbol.createSimple({
                "color": couleurs[min(i, len(couleurs) - 1)].name(),
                "outline_color": "#7f7f7f", "outline_width": "0.15", "outline_width_unit": "MM"})
            nouvelles.append(QgsRendererRange(bas, haut, symbole, libelle))
        communes.setRenderer(QgsGraduatedSymbolRenderer(rendu.classAttribute(), nouvelles))
    communes.triggerRepaint()
    journal("   OK : opacité 100 %, classes arrondies")
except Exception:
    erreur("1a")

journal("-> étape 1b : étiquettes des pôles")
try:
    reglages = QgsPalLayerSettings(poles.labeling().settings()) if poles.labeling() else QgsPalLayerSettings()
    reglages.fieldName = "regexp_replace(\"pole\", '^P.le ', '')"  # retire "Pôle "
    reglages.isExpression = True
    reglages.placement = SUR_POINT
    reglages.offsetUnits = MM_RENDU

    texte = reglages.format()
    texte.setColor(QColor("#333333"))
    texte.setSize(11)
    f = QFont(POLICE)
    f.setBold(True)
    texte.setFont(f)
    tampon = texte.buffer()
    tampon.setEnabled(True)
    tampon.setSize(1.0)
    tampon.setSizeUnit(MM_RENDU)
    tampon.setColor(QColor("white"))
    texte.setBuffer(tampon)
    reglages.setFormat(texte)

    # décalages (en mm) pour les pôles trop petits : l'étiquette sort, une ligne d'appel la relie
    # (x positif = vers la droite ; y positif = vers le bas)
    reglages.displayAll = True  # afficher toutes les étiquettes, même en cas de chevauchement
    decalage = ("CASE "
                "WHEN \"pole\" ILIKE '%Nokou%' THEN '8,12' "
                "WHEN \"pole\" ILIKE '%Sud-Ouest%' THEN '-17,4' "
                "WHEN \"pole\" ILIKE '%Sud-Est%' THEN '15,-2' "
                "ELSE '0,0' END")
    proprietes = reglages.dataDefinedProperties()
    proprietes.setProperty(PROP_DECALAGE, QgsProperty.fromExpression(decalage))
    reglages.setDataDefinedProperties(proprietes)

    appel = QgsSimpleLineCallout()
    appel.setEnabled(True)
    reglages.setCallout(appel)

    poles.setLabeling(QgsVectorLayerSimpleLabeling(reglages))
    poles.setLabelsEnabled(True)
    poles.triggerRepaint()
    journal("   OK : étiquettes reformatées")
except Exception:
    erreur("1b")

# =====================================================================
# 2. NOUVELLE MISE EN PAGE A4 PORTRAIT
# =====================================================================
journal("-> étape 2 : création de la mise en page")
NOM = "Carte densite (script)"
gestionnaire = projet.layoutManager()
ancienne = gestionnaire.layoutByName(NOM)
if ancienne:
    gestionnaire.removeLayout(ancienne)

mp = QgsPrintLayout(projet)
mp.initializeDefaults()
mp.setName(NOM)
gestionnaire.addLayout(mp)
mp.pageCollection().page(0).setPageSize("A4", PORTRAIT)


def placer(objet, x, y, l, h, identifiant):
    mp.addLayoutItem(objet)
    objet.setId(identifiant)
    objet.attemptMove(QgsLayoutPoint(x, y, MM))
    objet.attemptResize(QgsLayoutSize(l, h, MM))
    return objet


def format_texte(taille, gras=False, couleur="#222222"):
    tf = QgsTextFormat()
    fo = QFont(POLICE)
    fo.setBold(gras)
    tf.setFont(fo)
    tf.setSize(taille)
    tf.setColor(QColor(couleur))
    return tf


def etiquette(txt, x, y, l, h, taille, ident, gras=False, couleur="#222222",
              alignement=Qt.AlignLeft, fond=None):
    lab = QgsLayoutItemLabel(mp)
    lab.setText(txt)
    try:
        lab.setTextFormat(format_texte(taille, gras, couleur))
    except AttributeError:  # QGIS < 3.24
        fo = QFont(POLICE, int(taille))
        fo.setBold(gras)
        lab.setFont(fo)
        lab.setFontColor(QColor(couleur))
    lab.setHAlign(alignement)
    lab.setVAlign(Qt.AlignVCenter)
    if fond:
        lab.setBackgroundEnabled(True)
        lab.setBackgroundColor(QColor(*fond) if isinstance(fond, tuple) else QColor(fond))
        lab.setMarginX(2)
        lab.setMarginY(1.5)
    return placer(lab, x, y, l, h, ident)


# --- Titre et sous-titre ---
etiquette("Bénin : 1 habitant sur 5 vit sur 1 % du territoire",
          12, 9, 186, 11, 20, "titre", gras=True, alignement=Qt.AlignHCenter)
etiquette("Densité de population par commune et pôles de développement territorial (RGPH4, 2013)",
          12, 20, 186, 6, 11, "sous_titre", couleur="#555555", alignement=Qt.AlignHCenter)

# --- Carte ---
journal("-> carte")
X_C, Y_C, L_C, H_C = 16, 32, 178, 246   # carte agrandie jusqu'en bas de la page
carte = QgsLayoutItemMap(mp)
placer(carte, X_C, Y_C, L_C, H_C, "carte")
carte.setCrs(projet.crs())
emprise = communes.extent()
hauteur_sol = emprise.height() * 1.08
largeur_sol = hauteur_sol / H_C * L_C
xmin = emprise.xMinimum() - 0.05 * emprise.width()   # Bénin à gauche, place libre à droite
ymin = emprise.yMinimum() - 0.04 * emprise.height()
carte.setExtent(QgsRectangle(xmin, ymin, xmin + largeur_sol, ymin + hauteur_sol))
carte.setFrameEnabled(True)
carte.setFrameStrokeColor(QColor("black"))
carte.setFrameStrokeWidth(QgsLayoutMeasurement(0.4, MM))
journal("   OK : carte placée")

# --- Grille en degrés (graduations sur le bord, pas de lignes sur la carte) ---
journal("-> grille")
try:
    grille = QgsLayoutItemMapGrid("Graticule", carte)
    carte.grids().addGrid(grille)
    grille.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    grille.setUnits(enum("Qgis.MapGridUnit.MapUnits", "QgsLayoutItemMapGrid.MapUnit"))
    grille.setIntervalX(1.0)
    grille.setIntervalY(1.0)
    grille.setStyle(enum("Qgis.MapGridStyle.FrameAndAnnotationsOnly", "QgsLayoutItemMapGrid.FrameAnnotationsOnly"))
    grille.setFrameStyle(enum("Qgis.MapGridFrameStyle.ExteriorTicks", "QgsLayoutItemMapGrid.ExteriorTicks"))
    grille.setFrameWidth(1.5)
    grille.setAnnotationEnabled(True)
    grille.setAnnotationFormat(enum("Qgis.MapGridAnnotationFormat.CustomFormat", "QgsLayoutItemMapGrid.CustomFormat"))
    grille.setAnnotationExpression(
        "CASE WHEN @grid_axis = 'x' THEN to_string(@grid_number) || '°E' "
        "ELSE to_string(@grid_number) || '°N' END")
    VERTICAL = enum("Qgis.MapGridAnnotationDirection.Vertical", "QgsLayoutItemMapGrid.Vertical")
    HORIZONTAL = enum("Qgis.MapGridAnnotationDirection.Horizontal", "QgsLayoutItemMapGrid.Horizontal")
    for cote in ("Left", "Right"):
        grille.setAnnotationDirection(VERTICAL, enum("Qgis.MapGridBorderSide." + cote, "QgsLayoutItemMapGrid." + cote))
    for cote in ("Top", "Bottom"):
        grille.setAnnotationDirection(HORIZONTAL, enum("Qgis.MapGridBorderSide." + cote, "QgsLayoutItemMapGrid." + cote))
    grille.setAnnotationFrameDistance(1.0)
    try:
        grille.setAnnotationTextFormat(format_texte(7, couleur="#444444"))
    except AttributeError:
        grille.setAnnotationFont(QFont(POLICE, 7))
    carte.updateBoundingRect()
    journal("   OK : grille")
except Exception:
    erreur("grille")

# --- Colonne de droite (posée sur le Nigeria, fond blanc semi-transparent) ---
# Tous les blocs commencent au même X et ont la même largeur (alignement)
# Ordre de haut en bas : flèche, légende, sources, chiffres clés, échelle
X_D, L_D = 143, 48
BLANC = (255, 255, 255, 215)

journal("-> flèche du Nord")
try:
    fleche_svg = os.path.join(QgsApplication.pkgDataPath(), "svg", "arrows", "NorthArrow_02.svg")
    if os.path.exists(fleche_svg):
        nord = QgsLayoutItemPicture(mp)
        nord.setPicturePath(fleche_svg)
        nord.setLinkedMap(carte)
        placer(nord, 178, 37, 12, 16, "fleche_nord")
    else:
        etiquette("N\n▲", 178, 37, 12, 16, 14, "fleche_nord", gras=True, alignement=Qt.AlignHCenter)
    journal("   OK : flèche du Nord")
except Exception:
    erreur("flèche du Nord")

journal("-> légende")
try:
    legende = QgsLayoutItemLegend(mp)
    placer(legende, X_D, 60, L_D, 50, "legende")
    legende.setLinkedMap(carte)
    legende.setTitle("")
    legende.setAutoUpdateModel(False)
    racine = legende.model().rootGroup()
    a_retirer = []
    for noeud in racine.findLayers():
        couche = noeud.layer()
        if couche is None:
            continue
        if couche.name() == "communes_pop":
            noeud.setCustomProperty("legend/title-label", "Densité (hab./km²)")
        elif couche.name() == "poles":
            noeud.setCustomProperty("legend/title-label", "Limites des pôles")
            # couche à symbole unique : le texte affiché est celui du symbole
            QgsMapLayerLegendUtils.setLegendNodeUserLabel(noeud, 0, "Limites des pôles")
            legende.model().refreshLayerLegend(noeud)
        else:
            a_retirer.append(couche)
    for couche in a_retirer:  # on retire APRÈS la boucle (plus sûr)
        racine.removeLayer(couche)
    journal("   couches retirées de la légende :", ", ".join(c.name() for c in a_retirer))

    for composant, taille, gras in (("Subgroup", 10, True), ("SymbolLabel", 9.5, False)):
        cle = enum("Qgis.LegendComponent." + composant, "QgsLegendStyle." + composant)
        st = legende.rstyle(cle)
        try:
            st.setTextFormat(format_texte(taille, gras))
        except AttributeError:
            fo = QFont(POLICE, int(taille))
            fo.setBold(gras)
            st.setFont(fo)
    legende.setSymbolWidth(7)
    legende.setSymbolHeight(4.5)
    legende.setBackgroundEnabled(True)
    legende.setBackgroundColor(QColor(*BLANC))
    legende.setFrameEnabled(False)
    try:
        legende.updateLegend()
    except AttributeError:
        pass
    legende.adjustBoxSize()
    journal("   OK : légende")
except Exception:
    erreur("légende")

journal("-> barre d'échelle")
try:
    echelle = QgsLayoutItemScaleBar(mp)
    echelle.setStyle("Single Box")
    echelle.setLinkedMap(carte)
    echelle.setUnits(KM)
    echelle.setUnitLabel("km")
    echelle.setSegmentSizeMode(enum("Qgis.ScaleBarSegmentSizeMode.Fixed", "QgsScaleBarSettings.SegmentSizeFixed"))
    echelle.setUnitsPerSegment(50)
    echelle.setNumberOfSegmentsLeft(0)
    echelle.setNumberOfSegments(2)
    echelle.setHeight(2)
    try:
        echelle.setTextFormat(format_texte(9))
    except AttributeError:
        echelle.setFont(QFont(POLICE, 9))
    placer(echelle, X_D, 262, 45, 10, "echelle")  # en bas de la colonne, près de la côte
    try:
        echelle.resizeToMinimumWidth()
    except AttributeError:
        pass
    journal("   OK : barre d'échelle")
except Exception:
    erreur("barre d'échelle")

journal("-> sources, chiffres clés, signature, cadre")
try:
    etiquette("Sources : INSAE, RGPH4 (2013) ; limites administratives IGN Bénin.\n"
              "Superficies et densités calculées sous PostGIS (UTM 31N).\n"
              "Fond de carte © contributeurs OpenStreetMap.",
              X_D, 118, L_D, 26, 7.5, "sources", couleur="#444444", fond=BLANC)

    # Chiffres clés lus dans la table poles de PostGIS
    try:
        par_pole = {ft["pole"]: ft for ft in poles.getFeatures()}
        gn = next(v for k, v in par_pole.items() if "Nokou" in k)
        ne = next(v for k, v in par_pole.items() if "Nord-Est" in k)
        bloc_gn = (f"Grand-Nokoué\n{nombre_fr(gn['part_population_pct'])} % de la population\n"
                   f"sur {nombre_fr(gn['part_territoire_pct'])} % du territoire\n"
                   f"({nombre_fr(gn['densite_hab_km2'], 0)} hab./km²)")
        bloc_ne = (f"Nord-Est\n{nombre_fr(ne['part_population_pct'])} % de la population\n"
                   f"sur {nombre_fr(ne['part_territoire_pct'])} % du territoire")
    except Exception as e:
        journal("   (chiffres clés écrits à la main :", e, ")")
        bloc_gn = "Grand-Nokoué\n19,8 % de la population\nsur 1,1 % du territoire\n(1 606 hab./km²)"
        bloc_ne = "Nord-Est\n20,8 % de la population\nsur 44,2 % du territoire"

    # Fond rouge très pâle pour faire ressortir le message ; titre en gras dans un bloc séparé
    ROSE = (253, 232, 226, 240)
    etiquette("CHIFFRES CLÉS (2013)", X_D, 152, L_D, 8, 11, "chiffres_titre",
              gras=True, couleur="#8B0000", fond=ROSE)
    #   = espace insécable : "1 %" ne sera jamais coupé en fin de ligne
    texte_cles = bloc_gn + "\n\n" + bloc_ne + "\n\n→ Autant d'habitants\nsur 1 % du pays\nque sur 44 %"
    etiquette(texte_cles.replace(" %", " %"),
              X_D, 160, L_D, 58, 10, "chiffres_cles", fond=ROSE)

    # Signature descendue pour ne pas toucher les coordonnées du bas de la carte
    etiquette("Réalisation : Akpéné Louange Roche KPOKPO  |  Analyste de données, Géomatique & IA  |  Décembre 2026",
              12, 284, 186, 6, 8, "signature", couleur="#555555", alignement=Qt.AlignHCenter)

    cadre = QgsLayoutItemShape(mp)
    cadre.setShapeType(RECTANGLE)
    cadre.setSymbol(QgsFillSymbol.createSimple({
        "color": "0,0,0,0", "outline_color": "#333333",
        "outline_width": "0.5", "outline_width_unit": "MM"}))
    placer(cadre, 5, 5, 200, 287, "cadre_page")
    journal("   OK : textes et cadre")
except Exception:
    erreur("textes et cadre")

mp.refresh()
journal("2. Mise en page '" + NOM + "' créée")

# =====================================================================
# 3. EXPORT PNG 300 dpi
# =====================================================================
journal("-> étape 3 : export PNG (peut prendre 1 minute, le temps de charger le fond OSM)")
try:
    chemin = os.path.join(projet.homePath(), "carte_densite_benin_2013.png")
    options = QgsLayoutExporter.ImageExportSettings()
    options.dpi = 300
    resultat = QgsLayoutExporter(mp).exportToImage(chemin, options)
    if resultat == SUCCES:
        journal("3. Image exportée :", chemin)
    else:
        journal("3. Echec de l'export (code", resultat, ")")
except Exception:
    erreur("export")

iface.openLayoutDesigner(mp)
journal("Terminé. Vérifiez la mise en page, puis Ctrl+S pour enregistrer le projet.")
