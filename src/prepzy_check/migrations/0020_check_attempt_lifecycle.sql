-- v0.22.1 dev(7) review P0.2: a check attempt is a small state machine, so a failure between stores is recoverable
-- and a duplicate request never runs the checker or bills twice.
--   processing  claimed by one request until lease_until (a crashed request's claim expires and can be taken over)
--   checked     the checker's result is stored; some downstream writes may still be missing (steps says which ran)
--   completed   every store has the attempt exactly once
--   failed      the check itself did not finish; the unit was refunded; a retry with the same key starts again
-- billed: this logical check has consumed its one unit (never consumed again for the same key).
ALTER TABLE check_attempts ADD COLUMN state TEXT NOT NULL DEFAULT 'completed';
ALTER TABLE check_attempts ADD COLUMN lease_until TEXT;
ALTER TABLE check_attempts ADD COLUMN billed INTEGER NOT NULL DEFAULT 0;
ALTER TABLE check_attempts ADD COLUMN steps TEXT NOT NULL DEFAULT '';
UPDATE check_attempts SET state = 'failed' WHERE result_json IS NULL;
