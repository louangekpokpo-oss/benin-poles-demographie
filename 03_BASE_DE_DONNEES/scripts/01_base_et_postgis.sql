-- =====================================================================
-- 01 - Création de la base et activation de PostGIS
-- Projet : Analyse géospatiale des pôles de développement territorial du Bénin
-- =====================================================================

-- A exécuter connecté à une autre base (par ex. "postgres") :
-- CREATE DATABASE benin_poles;

-- A exécuter connecté à la base benin_poles :
CREATE EXTENSION IF NOT EXISTS postgis;

-- Vérification
SELECT postgis_version();
