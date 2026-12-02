# CS2 Skin Studio AI — сервер

Локальный backend студии концептов и текстур. Это не клиент CS2: процесс не внедряется в игру и не взаимодействует с VAC. Модули генерации, текстур, Blender, рендера и выгрузки workshop подключены как контракты со stub-исполнителями. Их ответы помечены как тестовые ресурсы и не являются скинами CS2 или файлами Valve.

Интерфейс React в этот репозиторий не входит. Для него подготовлены CORS, OpenAPI и TypeScript-клиент в `frontend/src/api/`.

## Требования

Python 3.11 или новее. Основная система — Windows 10/11. Тот же сервер запускается на Linux (так устроены проверки в CI).

## Установка

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

На Linux: `python3 -m venv .venv` и `source .venv/bin/activate`.

## База

```powershell
alembic upgrade head
```

Миграция `0001_initial` создаёт таблицы SQLite. При старте приложение также вызывает `create_all`, поэтому схема совпадает с моделями SQLAlchemy.

Файл базы по умолчанию: `data/studio.sqlite3`.

## Запуск

```powershell
python -m backend
```

Сервер слушает только `http://127.0.0.1:8765`. Так он не открыт в локальную сеть. Чтобы сознательно слушать LAN, задайте `CS2SS_ALLOW_LAN=1` и `CS2SS_HOST`. Без флага адрес `0.0.0.0` отклоняется.

- Проверка: `GET /api/v1/health`
- Swagger: `http://127.0.0.1:8765/docs`
- OpenAPI: `http://127.0.0.1:8765/openapi.json`

Скрипты: `scripts/dev.ps1` и `scripts/dev.sh`.

## Проверки

```powershell
pytest
```

## Документы

- [docs/USER.md](docs/USER.md) — по-русски: статусы, библиотека, очередь, автостудия, ключи
- [docs/API.md](docs/API.md) — все маршруты
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — устройство и границы stub-модулей
- [docs/WEBSOCKET.md](docs/WEBSOCKET.md) — схема событий прогресса

## Секреты

Не кладите ключи в код и в git. Пример переменных без значений: `config/settings.example.env`. Мастер-ключ — `CS2SS_MASTER_KEY` или файл `data/master.key` (создаётся при первом запуске, права `0600` там, где ОС это позволяет). API ключей провайдера возвращает только последние 4 символа.

## Что сознательно не реализовано

`concept_generator`, `image_generation`, `texture_pipeline`, `material_engine`, `blender_worker`, `editors`, `charm_editor`, `sticker_editor`, `render_studio`, `workshop_export`, `similarity` содержат протокол и stub-воркер. Очередь их реально вызывает, результаты сохраняются, но это тестовые данные. CRUD проектов, концептов, файлов, коллекций, настроек и сама очередь реализованы.
