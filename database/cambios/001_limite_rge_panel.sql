-- ============================================================
-- 001 · MAS CONEXIONES PARA EL PANEL
-- Cada pestana del panel pide 7 datos a la vez y 5 de ellos usan
-- rge_panel. Con el limite de 5, dos pestanas abiertas al mismo
-- tiempo daban "too many connections for role rge_panel".
-- ============================================================
ALTER ROLE rge_panel CONNECTION LIMIT 20;
