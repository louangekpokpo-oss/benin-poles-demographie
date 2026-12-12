-- =====================================================================
-- 04 - Table des 6 pôles (contours fusionnés + indicateurs)
-- =====================================================================

DROP TABLE IF EXISTS poles;

CREATE TABLE poles AS
SELECT c.pdt AS pole,
       COUNT(*) AS nb_communes,
       SUM(p.pop2013_total) AS population_2013,
       ROUND((SUM(p.pop2013_total) * 100.0 / SUM(SUM(p.pop2013_total)) OVER ())::numeric, 1) AS part_population_pct,
       ROUND((SUM(ST_Area(c.geom)) / 1000000)::numeric, 0) AS superficie_km2,
       ROUND((SUM(ST_Area(c.geom)) * 100.0 / SUM(SUM(ST_Area(c.geom))) OVER ())::numeric, 1) AS part_territoire_pct,
       ROUND((SUM(p.pop2013_total) / (SUM(ST_Area(c.geom)) / 1000000))::numeric, 1) AS densite_hab_km2,
       -- ST_Multi : toujours des MultiPolygon (ST_Union peut renvoyer
       -- un Polygon pour certains pôles et un MultiPolygon pour d'autres,
       -- ce que QGIS affiche alors comme deux couches "poles")
       -- ST_Force2D : la couche IGN contient une coordonnée Z (altitude) inutile ici
       ST_Multi(ST_Force2D(ST_Union(c.geom)))::geometry(MultiPolygon, 32631) AS geom
FROM communes c
JOIN population p ON c.code_com = p.code_com
GROUP BY c.pdt;

ALTER TABLE poles ADD COLUMN id serial PRIMARY KEY;

-- Résultat
SELECT pole, nb_communes, population_2013, part_population_pct,
       part_territoire_pct, densite_hab_km2
FROM poles
ORDER BY population_2013 DESC;
