-- Up Migration
-- AF-20261220-15: 73% of technical_signal_observations rows recorded only the updated_at stamp.
CREATE OR REPLACE FUNCTION journal_technical_signal_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
  new_row JSONB := CASE WHEN TG_OP = 'DELETE' THEN '{}'::jsonb ELSE to_jsonb(NEW) END;
  old_row JSONB := CASE WHEN TG_OP = 'INSERT' THEN '{}'::jsonb ELSE to_jsonb(OLD) END;
  changed JSONB := '{}'::jsonb;
  previous JSONB := '{}'::jsonb;
  column_name TEXT;
  column_value JSONB;
  signal_symbol TEXT := CASE WHEN TG_OP = 'DELETE' THEN OLD.symbol ELSE NEW.symbol END;
  signal_day DATE := CASE WHEN TG_OP = 'DELETE' THEN OLD.date ELSE NEW.date END;
  writer TEXT := COALESCE(
    NULLIF(current_setting('bsi.writer', true), ''),
    NULLIF(current_setting('application_name', true), ''),
    'unknown'
  );
BEGIN
  IF TG_OP = 'INSERT' THEN
    FOR column_name, column_value IN
      SELECT key, value FROM jsonb_each(new_row - ARRAY['symbol', 'date'])
      WHERE value <> 'null'::jsonb
    LOOP
      changed := changed || jsonb_build_object(column_name, column_value);
    END LOOP;
  ELSIF TG_OP = 'UPDATE' THEN
    FOR column_name, column_value IN
      SELECT key, value FROM jsonb_each(new_row - ARRAY['symbol', 'date'])
    LOOP
      IF (old_row -> column_name) IS DISTINCT FROM column_value THEN
        changed := changed || jsonb_build_object(column_name, column_value);
        previous := previous || jsonb_build_object(column_name, old_row -> column_name);
      END IF;
    END LOOP;
    -- updated_at is stamped by a BEFORE trigger on every write, so alone it means nothing changed.
    IF changed - 'updated_at' = '{}'::jsonb THEN
      RETURN NEW;
    END IF;
  ELSE
    changed := old_row - ARRAY['symbol', 'date'];
  END IF;

  INSERT INTO technical_signal_observations
    (symbol, signal_date, operation, writer_hint, changed_columns, values_json,
     previous_values_json)
  VALUES
    (signal_symbol, signal_day, TG_OP, writer,
     ARRAY(SELECT key FROM jsonb_object_keys(changed) AS key ORDER BY key),
     changed, CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE previous END);

  RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$;

-- Down Migration
CREATE OR REPLACE FUNCTION journal_technical_signal_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
  new_row JSONB := CASE WHEN TG_OP = 'DELETE' THEN '{}'::jsonb ELSE to_jsonb(NEW) END;
  old_row JSONB := CASE WHEN TG_OP = 'INSERT' THEN '{}'::jsonb ELSE to_jsonb(OLD) END;
  changed JSONB := '{}'::jsonb;
  previous JSONB := '{}'::jsonb;
  column_name TEXT;
  column_value JSONB;
  signal_symbol TEXT := CASE WHEN TG_OP = 'DELETE' THEN OLD.symbol ELSE NEW.symbol END;
  signal_day DATE := CASE WHEN TG_OP = 'DELETE' THEN OLD.date ELSE NEW.date END;
  writer TEXT := COALESCE(
    NULLIF(current_setting('bsi.writer', true), ''),
    NULLIF(current_setting('application_name', true), ''),
    'unknown'
  );
BEGIN
  IF TG_OP = 'INSERT' THEN
    FOR column_name, column_value IN
      SELECT key, value FROM jsonb_each(new_row - ARRAY['symbol', 'date'])
      WHERE value <> 'null'::jsonb
    LOOP
      changed := changed || jsonb_build_object(column_name, column_value);
    END LOOP;
  ELSIF TG_OP = 'UPDATE' THEN
    FOR column_name, column_value IN
      SELECT key, value FROM jsonb_each(new_row - ARRAY['symbol', 'date'])
    LOOP
      IF (old_row -> column_name) IS DISTINCT FROM column_value THEN
        changed := changed || jsonb_build_object(column_name, column_value);
        previous := previous || jsonb_build_object(column_name, old_row -> column_name);
      END IF;
    END LOOP;
    IF changed = '{}'::jsonb THEN
      RETURN NEW;
    END IF;
  ELSE
    changed := old_row - ARRAY['symbol', 'date'];
  END IF;

  INSERT INTO technical_signal_observations
    (symbol, signal_date, operation, writer_hint, changed_columns, values_json,
     previous_values_json)
  VALUES
    (signal_symbol, signal_day, TG_OP, writer,
     ARRAY(SELECT key FROM jsonb_object_keys(changed) AS key ORDER BY key),
     changed, CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE previous END);

  RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$;
