-- Shared by PostgreSQL 17 and browser PGlite. One schema per installation.
CREATE SCHEMA IF NOT EXISTS market_lab;
SET search_path TO market_lab, public;
CREATE TABLE IF NOT EXISTS runs (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started double precision NOT NULL DEFAULT extract(epoch FROM clock_timestamp()),
    trigger text NOT NULL, state text NOT NULL, error text, records integer DEFAULT 0,
    duration_ms double precision
);
CREATE TABLE IF NOT EXISTS snapshot (
    symbol text, day integer, payload jsonb NOT NULL,
    run_id integer NOT NULL REFERENCES runs(id), PRIMARY KEY(symbol, day)
);
CREATE TABLE IF NOT EXISTS alerts (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY, code text NOT NULL,
    first_run integer NOT NULL REFERENCES runs(id), last_run integer NOT NULL REFERENCES runs(id),
    occurrences integer NOT NULL DEFAULT 1, resolved_by integer REFERENCES runs(id)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_error ON alerts(code) WHERE resolved_by IS NULL;

CREATE OR REPLACE FUNCTION market_lab.process_batch(origin text, items jsonb, input_error text)
RETURNS jsonb LANGUAGE plpgsql SET search_path = pg_temp, market_lab, pg_catalog AS $$
DECLARE
    batch integer;
    reason text := input_error;
    t timestamptz := clock_timestamp();
    written integer := 0;
BEGIN
    IF NOT pg_try_advisory_xact_lock(63701904) THEN
        RAISE EXCEPTION 'Batch in progress' USING ERRCODE = '55P03';
    END IF;
    INSERT INTO runs(trigger,state) VALUES(origin,'running') RETURNING id INTO batch;
    -- The inner block is a savepoint. An exception restores the previous snapshot.
    BEGIN
        IF reason IS NOT NULL THEN RAISE EXCEPTION 'Invalid input'; END IF;
        CREATE TEMP TABLE bars (
            symbol text NOT NULL, day integer NOT NULL, close bigint NOT NULL,
            volume bigint NOT NULL, PRIMARY KEY(symbol,day)
        ) ON COMMIT DROP;
        INSERT INTO bars SELECT * FROM jsonb_to_recordset(items)
            AS x(symbol text, day integer, close bigint, volume bigint);
        IF (SELECT count(*) FROM bars) <> 240 OR EXISTS (
            SELECT FROM bars WHERE symbol NOT IN ('A','B','C') OR day NOT BETWEEN 1 AND 80
        ) THEN
            reason := 'COVERAGE';
            RAISE EXCEPTION 'Incomplete series';
        END IF;
        IF EXISTS (SELECT FROM bars WHERE close NOT BETWEEN 1 AND 100000000
            OR volume NOT BETWEEN 0 AND 10000000000) THEN
            reason := 'RANGE';
            RAISE EXCEPTION 'Out of range';
        END IF;
        DELETE FROM snapshot;
        INSERT INTO snapshot(symbol, day, payload, run_id)
            SELECT r.symbol,r.day,to_jsonb(r),batch FROM (
                /* SCREEN_QUERY */
            ) AS r;
        GET DIAGNOSTICS written = ROW_COUNT;
        IF written <> 240 THEN RAISE EXCEPTION 'Invalid result size'; END IF;
        UPDATE alerts SET resolved_by=batch WHERE resolved_by IS NULL;
    EXCEPTION
        WHEN unique_violation THEN reason := 'DUPLICATE';
        WHEN OTHERS THEN
            reason := coalesce(reason,'INTERNAL');
            IF reason = 'INTERNAL' THEN RAISE WARNING 'Batch failed SQLSTATE %', SQLSTATE; END IF;
    END;
    IF reason IS NOT NULL THEN
        written := 0;
        INSERT INTO alerts(code,first_run,last_run) VALUES(reason,batch,batch)
        ON CONFLICT(code) WHERE resolved_by IS NULL DO UPDATE
            SET last_run=excluded.last_run,occurrences=alerts.occurrences+1;
    END IF;
    UPDATE runs SET state=CASE WHEN reason IS NULL THEN 'success' ELSE 'failed' END,
        error=reason,records=written,duration_ms=round(extract(epoch FROM clock_timestamp()-t)*1000,2)
        WHERE id=batch;
    RETURN (SELECT to_jsonb(r) FROM runs r WHERE id=batch);
END;
$$;

CREATE OR REPLACE VIEW market_lab.dashboard AS
SELECT jsonb_build_object(
    'total',count(*), 'failures',count(*) FILTER(WHERE state='failed'),
    'last_success',max(started) FILTER(WHERE state='success'),
    'version',(SELECT max(run_id) FROM snapshot),
    'records',(SELECT count(*) FROM snapshot),
    'runs',coalesce((SELECT jsonb_agg(r ORDER BY id DESC) FROM
        (SELECT * FROM runs ORDER BY id DESC LIMIT 12) r),'[]'::jsonb),
    'alerts',coalesce((SELECT jsonb_agg(a ORDER BY (resolved_by IS NULL) DESC,id DESC) FROM
        (SELECT * FROM alerts ORDER BY (resolved_by IS NULL) DESC,id DESC LIMIT 8) a),'[]'::jsonb)
) AS status FROM runs;
