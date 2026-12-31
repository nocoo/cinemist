CREATE TABLE IF NOT EXISTS issues (
  id TEXT PRIMARY KEY,
  dir_name TEXT NOT NULL,
  issue_number TEXT NOT NULL,
  sort_num INTEGER,
  date TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'preprod',
  title TEXT NOT NULL,
  english_title TEXT NOT NULL DEFAULT '',
  logline TEXT NOT NULL DEFAULT '',
  poster_url TEXT NOT NULL DEFAULT '',
  library_name TEXT NOT NULL DEFAULT 'films',
  summary_json TEXT NOT NULL,
  detail_json TEXT NOT NULL,
  content_sha256 TEXT NOT NULL,
  updated_at INTEGER NOT NULL,
  published_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_issues_order
  ON issues (sort_num DESC, date DESC, id ASC);

CREATE INDEX IF NOT EXISTS idx_issues_status
  ON issues (status);
