-- v0.22.1: "Solve it step by step" (guided.py), adapted from the Prepzy.ai doubt solver for SAT, GRE and GMAT maths.
-- One row per guided attempt at one bank question. Durable (the Prepzy.ai sessions lived in server memory and were
-- lost on restart). Student data: erasure.py deletes it; retention.py deletes rows after GUIDED_SESSION_DAYS.
CREATE TABLE IF NOT EXISTS guided_sessions (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, item_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',          -- open | solved | revealed
  stuck INTEGER NOT NULL DEFAULT 0,             -- hint requests so far (help level = min(stuck, 5))
  revealed INTEGER NOT NULL DEFAULT 0,          -- solution steps shown so far
  working TEXT NOT NULL DEFAULT '',
  turns TEXT NOT NULL DEFAULT '[]',             -- [{who: student|prepzy, kind, text}]
  created TEXT NOT NULL DEFAULT (datetime('now')), updated TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS guided_student ON guided_sessions (student, item_id);
