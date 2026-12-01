-- Session 4.4: the marketing chat (site_chat.py, owner decision D16). No student column: visitors have no account.
-- site_chat_usage holds counters only (day, scope, n); scope is 'all' or a keyed hash of the visitor's address, never the
-- address. site_contacts holds the email a visitor chose to give, with the consent version, so it can be answered and deleted.
-- retention.py deletes usage rows after 2 days and contacts after SITE_CONTACT_DAYS; erasure.py lists both as not student data.
CREATE TABLE IF NOT EXISTS site_chat_usage (day TEXT NOT NULL, scope TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, scope));
CREATE TABLE IF NOT EXISTS site_contacts (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, email TEXT NOT NULL, message TEXT, consent_version TEXT NOT NULL,
  source TEXT NOT NULL, ip_key TEXT, created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS site_contacts_email ON site_contacts (email);
