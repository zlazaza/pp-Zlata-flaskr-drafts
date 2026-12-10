# Перечень изменений

Модуль черновиков публикаций интегрирован в приложение Flaskr (`examples/tutorial` из репозитория Flask). Исходная версия помечена тегом `baseline`. Сравнить с ней можно командой `git diff baseline --stat`.

Автор: Дорофеева Злата, группа И9-23А, вариант 13.

## Изменённые файлы исходного приложения

| Файл | Что изменено |
|---|---|
| `flaskr/schema.sql` | В таблицу `post` добавлены столбцы `published_at` и `status` (допустимые значения `draft` и `published`, по умолчанию `published`), добавлены два индекса |
| `flaskr/blog.py` | Добавлены константы состояний, функции `_now`, `_read_status`, `get_visible_post`, маршруты `drafts`, `detail`, `publish`. Изменены `index` (только опубликованные, сортировка по дате публикации), `get_post` (404 для чужого черновика), `create` и `update` (чтение и сохранение состояния), `delete` (переход после удаления черновика) |
| `flaskr/templates/base.html` | Добавлена ссылка «Мои черновики» для авторизованного пользователя |
| `flaskr/templates/blog/index.html` | Заголовок записи стал ссылкой, выводится дата публикации |
| `flaskr/templates/blog/create.html` | Подключён выбор состояния |
| `flaskr/templates/blog/update.html` | Подключён выбор состояния |

## Добавленные файлы

| Файл | Назначение |
|---|---|
| `flaskr/templates/blog/_status_select.html` | Выбор состояния записи в редакторе |
| `flaskr/templates/blog/drafts.html` | Список собственных черновиков с действиями «Edit» и «Опубликовать» |
| `flaskr/templates/blog/detail.html` | Просмотр записи по прямой ссылке |
| `migrations/001_post_status.sql` | Миграция для базы, созданной до модуля |
| `tests/test_drafts.py` | Автоматические тесты модуля |
| `tests/TESTING.md` | Описание тестов и результаты |
| `test-data/form_cases.json` | Корректные, граничные и ошибочные данные для формы |
| `test-data/seed.sql` | Данные для ручной проверки |
| `TASK.md`, `BASELINE.md`, `README.md`, `docs/CHANGES.md` | Документация |

## Не изменялись

`flaskr/__init__.py`, `flaskr/auth.py`, `flaskr/db.py`, `tests/conftest.py`, `tests/data.sql`, `tests/test_blog.py` и остальные исходные тесты.

## Соответствие требованиям

| Требование | Где реализовано | Чем проверено |
|---|---|---|
| FR-1 Состояние записи | `schema.sql` (`status`), `create`, `update` в `blog.py` | `test_both_kinds_are_stored` |
| FR-2 Выбор состояния в редакторе | `_status_select.html`, `create.html`, `update.html` | `test_editor_has_status_select`, `test_update_selects_current_status`, `test_update_changes_state_both_ways` |
| FR-3 В ленте только опубликованные | `index` в `blog.py` | `test_feed_hides_drafts_from_everyone`, `test_feed_sorted_by_publication_date` |
| FR-4 Список собственных черновиков | `drafts` в `blog.py`, `drafts.html` | `test_drafts_shows_only_own`, `test_drafts_requires_login` |
| FR-5 Редактирование и публикация из списка | `update`, `publish` в `blog.py`, `drafts.html` | `test_publish_moves_draft_to_feed`, `test_publish_only_by_post`, `test_publish_already_published_does_not_change_date` |
| FR-6 Закрытый доступ к чужому черновику | `get_post`, `get_visible_post`, `detail` в `blog.py` | `test_guest_cannot_open_draft`, `test_other_user_gets_404_on_foreign_draft`, `test_missing_post_and_foreign_draft_look_the_same` |
| FR-7 Проверка вводимых данных | `_read_status`, проверка заголовка в `create` и `update` | `test_create_form_cases`, `test_update_without_status_keeps_state`, `test_update_with_unknown_status_keeps_state`, `test_html_in_title_is_escaped` |
| FR-8 Совместимость с исходным приложением | значение по умолчанию `published`, `migrations/001_post_status.sql` | все исходные тесты, `test_existing_posts_are_published` |

## Личный вклад

- Проанализировала исходное приложение Flaskr, зафиксировала исходную версию (коммит, лицензия, тег `baseline`) и выполнила базовую проверку: 24 теста и ручной сценарий.
- Сформулировала требования и критерии приёмки (`TASK.md`).
- Реализовала состояния записи, выбор состояния в редакторе, общую ленту только из опубликованных записей, список «Мои черновики», публикацию и закрытый доступ к чужим черновикам.
- Написала автоматические тесты и наборы тестовых данных (корректные, граничные и ошибочные).
- Нашла с помощью тестов и исправила восемь дефектов первой версии модуля (таблица в `tests/TESTING.md`).
- Подготовила документацию: `README.md`, `TASK.md`, `BASELINE.md`, `tests/TESTING.md`, `docs/CHANGES.md`.
