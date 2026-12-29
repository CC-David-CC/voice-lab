-- A snapshot is a portable book revision, never a pointer to a mutable draft.
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS edition (
  revision TEXT PRIMARY KEY NOT NULL, book_id TEXT NOT NULL, title TEXT NOT NULL,
  imported TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS history ON edition(book_id, imported);
CREATE TABLE IF NOT EXISTS character (
  revision TEXT NOT NULL REFERENCES edition, role_id TEXT NOT NULL, name TEXT NOT NULL,
  description TEXT NOT NULL, appearance TEXT NOT NULL, direction TEXT NOT NULL,
  voice TEXT NOT NULL, voice_revision INTEGER, recipe TEXT, brief TEXT NOT NULL,
  PRIMARY KEY (revision, role_id), UNIQUE (revision, name)
);
CREATE TABLE IF NOT EXISTS passage (
  revision TEXT NOT NULL REFERENCES edition, passage_id TEXT NOT NULL,
  position INTEGER NOT NULL CHECK (position>0), speaker TEXT, words TEXT NOT NULL,
  PRIMARY KEY (revision, passage_id), UNIQUE(revision,position),
  FOREIGN KEY (revision,speaker) REFERENCES character(revision,role_id)
);
CREATE TABLE IF NOT EXISTS development (
  revision TEXT NOT NULL, change_id TEXT NOT NULL, role_id TEXT NOT NULL, passage_id TEXT NOT NULL,
  description TEXT, appearance TEXT, direction TEXT, voice TEXT, voice_revision INTEGER, recipe TEXT,
  PRIMARY KEY (revision,change_id), UNIQUE(revision,role_id,passage_id),
  CHECK (coalesce(description,appearance,direction,voice) IS NOT NULL),
  FOREIGN KEY (revision,role_id) REFERENCES character,
  FOREIGN KEY (revision,passage_id) REFERENCES passage
);
-- Resolve every field separately so changing clothes does not cancel a prior recast.
-- null carries a value forward. An empty voice is an explicit decision to uncast.
CREATE VIEW IF NOT EXISTS milestones AS
 SELECT d.*, p.position FROM development d JOIN passage p USING(revision,passage_id);
CREATE VIEW IF NOT EXISTS continuity AS
 SELECT p.revision,p.passage_id,p.position,p.speaker,p.words,c.role_id,c.name,
   coalesce((SELECT description FROM milestones m
     WHERE m.revision=p.revision AND m.role_id=c.role_id AND m.position<=p.position
       AND m.description IS NOT NULL ORDER BY position DESC LIMIT 1),c.description) AS description,
   coalesce((SELECT appearance FROM milestones m
     WHERE m.revision=p.revision AND m.role_id=c.role_id AND m.position<=p.position
       AND m.appearance IS NOT NULL ORDER BY position DESC LIMIT 1),c.appearance) AS appearance,
   coalesce((SELECT direction FROM milestones m
     WHERE m.revision=p.revision AND m.role_id=c.role_id AND m.position<=p.position
       AND m.direction IS NOT NULL ORDER BY position DESC LIMIT 1),c.direction) AS direction,
   coalesce(v.voice,c.voice) AS voice,
   CASE WHEN v.change_id IS NULL THEN c.voice_revision ELSE v.voice_revision END AS voice_revision,
   CASE WHEN v.change_id IS NULL THEN c.recipe ELSE v.recipe END AS recipe,
   CASE WHEN v.change_id IS NULL AND c.voice='brief' THEN c.brief ELSE '' END AS brief
 FROM passage p JOIN character c USING(revision)
 LEFT JOIN development v ON v.revision=p.revision AND v.change_id=(
   SELECT change_id FROM milestones m
   WHERE m.revision=p.revision AND m.role_id=c.role_id AND m.position<=p.position
     AND m.voice IS NOT NULL ORDER BY position DESC LIMIT 1);
