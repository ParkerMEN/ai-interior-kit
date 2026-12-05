# Схема базы знаний

## Типы страниц

| type | Папка | Назначение |
|---|---|---|
| `home`, `hot`, `log` | `knowledge/` | навигация, состояние, журнал |
| `room` | `rooms/` | помещение или зона: правила и требования |
| `system` | `systems/` | инженерная тема: свет, электрика, вода, климат |
| `case` | `cases/` | ошибки и удачные решения |
| `source` | `sources/` | один ролик, документ или автор |
| `requirement_projection`, `decision_projection`, `conflict_projection` | `registers/` | проекции CSV, собираются скриптом |
| `template` | `templates/` | заготовки страниц |

## Шапка страницы

Обязательные поля: `type`, `title`, `status`, `created`, `updated`, `category`, `sources`, `confidence`.

- `status`: `current`, `developing`, `blocked`, `staging`, `excluded`, `superseded`, `archived`.
- `confidence`: `high`, `medium`, `low`, `mixed`, `not_assessed`.

## Правила

1. `_raw/` не меняется: файлы не переписывают, не удаляют и не «нормализуют на месте».
2. Реестры в `registers/*.csv` — машинная истина. Страницы в `knowledge/registers/` собирает `kb.py sync-registers`.
3. У позиции автора всегда есть ссылка на ролик и таймкод. Текст — пересказ, не цитата.
4. Кадры и расшифровки чужих роликов в вики не вставляются.
5. Отменённое не стирается: статус `superseded` и ссылка на замену.
6. `hot.md` не длиннее 500 слов.
7. Одна формулировка правила живёт на одной странице; остальные на неё ссылаются.

## Операции

- **INGEST** — новый источник: заготовка → пересказ по эпизодам → правила на страницы комнат и систем → `index`, `hot`, `log` → `lint`.
- **QUERY** — вопрос: `hot` → `index` → 3–5 страниц → исходники. В ответе разделять факт, позицию автора, гипотезу и неизвестное.
- **SAVE** — решение: новая строка в CSV → `sync-registers` → `hot`, `log` → `lint`.
- **LINT** — `python knowledge/kb.py lint`.
