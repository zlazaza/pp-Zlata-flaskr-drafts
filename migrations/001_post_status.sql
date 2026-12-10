-- Миграция для уже существующей базы (без потери данных).
-- Запуск: sqlite3 instance/flaskr.sqlite < migrations/001_post_status.sql
-- Для новой базы достаточно: flask --app flaskr init-db

ALTER TABLE post ADD COLUMN published_at TIMESTAMP;
ALTER TABLE post ADD COLUMN status TEXT NOT NULL DEFAULT 'published'
  CHECK (status IN ('draft', 'published'));

-- все ранее созданные записи считаются опубликованными
UPDATE post SET published_at = created WHERE published_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_post_status_published ON post (status, published_at);
CREATE INDEX IF NOT EXISTS idx_post_author_status ON post (author_id, status);
