-- =====================================================================
-- 05 - Analyses exploratoires
-- =====================================================================

-- Les 5 plus grandes communes (km²)
SELECT code_com,
       nom_com,
       pdt,
       ROUND((ST_Area(geom) / 1000000)::numeric, 1) AS superficie_km2
FROM communes
ORDER BY superficie_km2 DESC
LIMIT 5;

-- Bilan par pôle : communes, population 2013, superficie, densité
SELECT c.pdt AS pole,
       COUNT(*) AS nb_communes,
       SUM(p.pop2013_total) AS population_2013,
       ROUND((SUM(ST_Area(c.geom)) / 1000000)::numeric, 0) AS superficie_km2,
       ROUND((SUM(p.pop2013_total) / (SUM(ST_Area(c.geom)) / 1000000))::numeric, 1) AS densite_hab_km2
FROM communes c
JOIN population p ON c.code_com = p.code_com
GROUP BY c.pdt
ORDER BY population_2013 DESC;
