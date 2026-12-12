-- =====================================================================
-- 03 - Vue des communes avec leurs indicateurs (couche pour QGIS)
-- =====================================================================
-- Superficies calculées à partir des limites IGN, en UTM 31N (EPSG:32631).

CREATE OR REPLACE VIEW communes_pop AS
SELECT c.id,
       c.code_com,
       c.nom_com,
       c.nom_dep,
       c.pdt AS pole,
       p.pop2013_total,
       p.pop2013_hommes,
       p.pop2013_femmes,
       ROUND((ST_Area(c.geom) / 1000000)::numeric, 1) AS superficie_km2,
       ROUND((p.pop2013_total / (ST_Area(c.geom) / 1000000))::numeric, 1) AS densite_hab_km2,
       ROUND((p.pop2013_hommes * 100.0 / p.pop2013_femmes)::numeric, 1) AS hommes_pour_100_femmes,
       c.geom
FROM communes c
JOIN population p ON c.code_com = p.code_com;

-- Vérification : les 5 communes les plus denses (Cotonou en tête)
SELECT nom_com, pole, densite_hab_km2
FROM communes_pop
ORDER BY densite_hab_km2 DESC
LIMIT 5;
