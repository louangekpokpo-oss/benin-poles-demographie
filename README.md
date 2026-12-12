# Bénin : 1 habitant sur 5 vit sur 1 % du territoire

**Analyse géospatiale de la répartition de la population du Bénin selon les six pôles de développement territorial**
(données du recensement RGPH4, 2013)

![Carte de densité de population du Bénin par commune et pôles de développement](04_CARTES/carte_densite_benin_2013.png)

---

## Résultat clé

| Pôle | Part de la population | Part du territoire | Densité |
|---|---|---|---|
| **Grand-Nokoué** | 19,8 % | 1,1 % | 1 606 hab./km² |
| **Nord-Est** | 20,8 % | 44,2 % | 41 hab./km² |

👉 **Autant d'habitants sur 1 % du pays que sur 44 %.** Le Grand-Nokoué (Cotonou et ses environs) est environ **40 fois plus dense** que le Nord-Est.

🗺️ **Carte interactive** : ouvrez [`04_CARTES/communes_densite_2013.geojson`](04_CARTES/communes_densite_2013.geojson) et cliquez sur une commune pour voir sa population et sa densité.

Ces écarts posent une question d'aménagement : pression foncière, transports et risques d'inondation au Sud ; distances d'accès aux services au Nord.

---

## Démarche

```
12 PDF officiels (RGPH4)  →  Excel (contrôles)  →  PostgreSQL / PostGIS  →  QGIS (carte)
                                                                        →  Power BI (à venir)
```

1. **Collecte** : population par commune extraite des 12 plaquettes départementales du RGPH4 (INSAE), récupérées via Internet Archive (site officiel indisponible).
2. **Contrôle qualité** (`02_DONNEES_TRAITEES/base_communes.xlsx`) :
   - hommes + femmes = total pour chacune des **77 communes** ;
   - somme des communes = total de chaque département = **total national (10 008 749 habitants)**.
3. **Base de données spatiale** (`03_BASE_DE_DONNEES/scripts/`) :
   - jointure des données de population aux limites communales par **code commune** (et non par nom, car les orthographes diffèrent selon les sources) ;
   - calcul des superficies et densités en **UTM zone 31N (EPSG:32631)**, une projection en mètres adaptée au calcul de surfaces ;
   - agrégation par pôle (`ST_Union`) et parts relatives (fonctions de fenêtre SQL).
4. **Cartographie** (`04_CARTES/`) : carte choroplèthe sous QGIS. La mise en page est entièrement **générée par un script PyQGIS**, donc reproductible.
5. **Carte web** : un script Python (GDAL/OGR) refait la jointure et le calcul des densités indépendamment de PostGIS, puis exporte un GeoJSON stylé que GitHub affiche comme carte interactive. Les résultats par pôle sont **identiques** à ceux de PostGIS (contrôle croisé).

---

## Outils

| Outil | Utilisation |
|---|---|
| **Power Query** (Power BI Desktop) | Extraction des tableaux depuis les PDF |
| **Excel** | Saisie structurée et contrôles de cohérence |
| **PostgreSQL 18 + PostGIS 3.6** | Base spatiale, jointures, calculs de surfaces et de densités |
| **QGIS 3.40** | Cartographie et mise en page |
| **Python (PyQGIS)** | Automatisation de la mise en page et de l'export |

---

## Organisation du dépôt

```
02_DONNEES_TRAITEES/     Population 2013 et 2002 par commune, avec contrôles
03_BASE_DE_DONNEES/      Scripts SQL numérotés (01 → 05), à exécuter dans l'ordre
04_CARTES/               Projet QGIS, carte finale (PNG 300 dpi) et script PyQGIS
05_ANALYSES/             Fichier Power BI (extraction Power Query)
```

Les **données brutes** (PDF du recensement, fichiers GeoJSON) ne sont pas versionnées ici ; leurs sources sont indiquées ci-dessous.

### Reproduire

1. Créer une base PostgreSQL avec PostGIS, puis exécuter les scripts `03_BASE_DE_DONNEES/scripts/01` à `05` dans l'ordre.
2. Ouvrir `04_CARTES/RS1.qgz` dans QGIS et adapter la connexion PostGIS.
3. Dans la console Python de QGIS, exécuter `04_CARTES/scripts/02_mise_en_page_complete.py` : la mise en page est créée et la carte exportée.

---

## Sources

- **Population** : INSAE (aujourd'hui INStaD), *Synthèse des principaux résultats du RGPH-4* (2013), plaquettes départementales.
- **Limites administratives et pôles de développement territorial** : fichiers GeoJSON, IGN Bénin.
- **Fond de carte** : © contributeurs OpenStreetMap.

## Limites

- Les superficies sont **calculées à partir des géométries** IGN ; elles peuvent différer légèrement des superficies officielles.
- Les données datent du **recensement de 2013** ; les estimations 2024 de l'INStaD seront intégrées dans une prochaine étape.
- Les chiffres 2002 du département du **Mono** présentent une incohérence et doivent être vérifiés avant toute analyse d'évolution.

## Prochaines étapes

- Tableau de bord **Power BI** connecté à la base PostGIS
- Évolution **2002 → 2013 → 2024** et projection de population en **Python**
- Analyse du **rapport hommes/femmes** par commune
- **Carte interactive** en ligne

---

**Autrice** : Akpéné Louange Roche KPOKPO, analyste de données (géomatique & IA)
