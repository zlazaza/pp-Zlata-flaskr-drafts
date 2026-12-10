-- Данные для ручной проверки модуля черновиков.
-- Пользователи: test / test  и  other / other.
-- Применение к пустой базе после `flask --app flaskr init-db`:
--   sqlite3 instance/flaskr.sqlite < test-data/seed.sql

INSERT INTO user (username, password)
VALUES
  ('test', 'pbkdf2:sha256:50000$TCI4GzcX$0de171a4f4dac32e3364c7ddc7c14f3e2fa61f2d17574483f7ffbb431b4acb2f'),
  ('other', 'pbkdf2:sha256:50000$kJPKsz6N$d2d4784f1b030a9761f5ccaeeaca413f27f2ecb76d6168407af962ddce849f79');

INSERT INTO post (title, body, author_id, created, status, published_at)
VALUES
  ('Опубликованная статья test', 'Видна всем', 1, '2026-01-10 10:00:00', 'published', '2026-01-10 10:00:00'),
  ('Черновик test', 'Виден только автору test', 1, '2026-01-11 10:00:00', 'draft', NULL),
  ('Опубликованная статья other', 'Видна всем', 2, '2026-01-12 10:00:00', 'published', '2026-01-12 10:00:00'),
  ('Черновик other', 'Виден только автору other', 2, '2026-01-13 10:00:00', 'draft', NULL);
