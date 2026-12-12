-- =====================================================================
-- 02 - Import des données et contrôles
-- =====================================================================
-- Les imports ont été faits depuis QGIS (Base de données > Gestionnaire BD
-- > PostGIS > benin_poles > public > Import de couche/fichier) :
--
--   * table "communes"   <- 01_DONNEES_BRUTES/communes-poles-developpement-territorial-utm31n.geojson
--                           clé primaire id, géométrie geom, SCR EPSG:32631,
--                           noms de champs en minuscules, index spatial
--   * table "population" <- 02_DONNEES_TRAITEES/base_communes.xlsx, onglet POP_2013
--                           sans géométrie, noms de champs en minuscules
--
-- Source des populations : INSAE, plaquettes "Synthèse des principaux
-- résultats du RGPH-4" (2013), une par département, via Internet Archive.

-- Contrôle 1 : 77 communes dans la couche géographique
SELECT COUNT(*) AS nb_communes FROM communes;

-- Contrôle 2 : 77 communes et 10 008 749 habitants (total officiel RGPH4 2013)
SELECT COUNT(*) AS nb_communes,
       SUM(pop2013_total) AS population_benin
FROM population;

-- Contrôle 3 : aucune commune de la carte sans population (doit renvoyer 0 ligne)
SELECT c.code_com, c.nom_com
FROM communes c
LEFT JOIN population p ON c.code_com = p.code_com
WHERE p.code_com IS NULL;
