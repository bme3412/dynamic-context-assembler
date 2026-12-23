-- A login that can read project 03's graph and nothing else. Run once as the admin user:
--   psql postgresql://postgres:postgres@localhost:5435/applied_ai -f sql/readonly_role.sql
-- Local development only: the password is the role name, and the database listens on localhost.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'router_ro') THEN
    CREATE ROLE router_ro LOGIN PASSWORD 'router_ro';
  END IF;
END $$;
ALTER ROLE router_ro SET default_transaction_read_only = on;
ALTER ROLE router_ro SET statement_timeout = '5s';
GRANT CONNECT ON DATABASE applied_ai TO router_ro;
GRANT USAGE ON SCHEMA graphrag TO router_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA graphrag TO router_ro;          -- tables and views
-- 03 rebuilds its tables; keep the grant on whatever it creates next.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA graphrag GRANT SELECT ON TABLES TO router_ro;
