-- v0.19.1: spend reserved by model calls that are not made for a signed-in student (system features
-- such as question generation, extraction without a session). A row lives only while its call is in
-- flight; ai_cost.py counts unexpired rows toward the global caps. No student data.
CREATE TABLE IF NOT EXISTS ai_holds (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feature TEXT NOT NULL, micro_usd INTEGER NOT NULL,
  created TEXT NOT NULL, expires REAL NOT NULL);
