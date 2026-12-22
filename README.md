# Хранение показаний датчиков с многоуровневым прореживанием

FastAPI + PostgreSQL 16: приём показаний, уровни `raw → 1min → 1hour → 1day`, графики, политика хранения и API. Пояснительная записка — `docs/poyasnitelnaya_zapiska.pdf`.

## Быстрый запуск на Windows через Docker Desktop

1. Установите [Docker Desktop](https://www.docker.com/products/docker-desktop/) и запустите его. Проверьте в PowerShell: `docker compose version`.
2. Откройте PowerShell **в папке проекта**. Создайте конфигурацию:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
   Замените `API_KEY=change-me-in-production` на собственный ключ, обязательно смените `POSTGRES_PASSWORD` **и пароль в `DATABASE_URL`**. 
3. Запустите:
   ```powershell
   docker compose up --build -d
   docker compose ps
   docker compose logs -f app
   ```
4. Откройте http://localhost:8000 (интерфейс) и http://localhost:8000/docs (описание API). `docker compose ps` должен показывать два работающих сервиса. БД доступна только локально на порту **55433**; внутри Compose её адрес — `db:5432`. Если порт 8000 занят, поменяйте левое число в `ports` сервиса `app`.

### Получить данные для просмотра

```powershell
docker compose exec app python scripts/seed_demo.py
```

Скрипт добавляет датчик `demo_boiler_temperature` и минутные измерения за последние два дня с небольшим запасом времени, затем строит агрегаты. Повторный запуск не создаёт дубликатов. В интерфейсе откройте «Показания», выберите уровень `1hour` и нажмите «Загрузить»; на дашборде отображаются числа строк. Веб-форма «Сгенерировать демо-данные» тоже работает, если ввести тот же `API_KEY`.

### Проверка API и базы данных

```powershell
docker compose exec app python -m pytest -q tests/test_postgres_integration.py
docker compose exec app python scripts/evaluate_score.py
```

Тесты создают **свою временную базу**, проверяют запись, повторную доставку, права доступа и защиту исторического агрегата после удаления части источника, затем удаляют временную базу. `score_evaluation.json` формируется в `measurements/`: это смешанная оценка (модель хранения/точности + SQL-замер текущей БД + четыре API-проверки), **не** единый промышленный бенчмарк. Порог времени запроса — 100 мс, число строк и сырые времена сохранены рядом с Score. Не сравнивайте оценку для маленькой демобазы с производительностью на 432 000 строках.

### Остановка и данные

```powershell
docker compose down
```

База остаётся в Docker volume `pgdata`. **Не запускайте `docker compose down -v`, если хотите сохранить данные**: `-v` удалит volume. Бэкап и восстановление потребуют отдельной настройки.

## Без Docker (PostgreSQL 16 уже установлен)

1. Создайте отдельную базу, например через `psql`: `CREATE DATABASE sensors_db;`. Не используйте чужую действующую базу: приложение создаёт свои таблицы при старте.
2. Установите Python 3.12 и выполните:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   notepad .env
   ```
3. В `.env` задайте `DATABASE_URL=postgresql+asyncpg://postgres:ВАШ_ПАРОЛЬ@localhost:5432/sensors_db` (специальные символы в пароле должны быть URL-кодированы) и `API_KEY`.
4. Запустите `.\.venv\Scripts\python.exe -m uvicorn src.app.main:app --host 127.0.0.1 --port 8000`, откройте адреса выше. В другом PowerShell установите `API_KEY` из `.env` и выполните `.\.venv\Scripts\python.exe scripts/seed_demo.py`.
5. Для тестов задайте `DATABASE_URL` в окружении на доступную базу PostgreSQL **с правом создавать временные базы**: `$env:DATABASE_URL='postgresql+asyncpg://postgres:ПАРОЛЬ@localhost:5432/postgres'`; затем `.\.venv\Scripts\python.exe -m pytest -q`. Для расчёта Score вместо `postgres` укажите имя базы, куда загружены демоданные.

## Особенности реализации

- `src/app/downsampling.py`: уровни перестраиваются только для бакетов, целиком лежащих в окне хранения исходного уровня. Бакет, пересекающий границу retention, не перезаписывается частичным пересчётом; порядок операций: агрегация → удаление. Транзакционная advisory lock предотвращает одновременные проходы планировщика и ручного API.
- `rollup_state` (`id`, `sensor_id`, `source_level`, `target_level`, `last_bucket_start`, `UNIQUE(sensor_id, source_level, target_level)`) предусмотрена в схеме, **но пока не используется**. Сейчас каждый проход повторно пересчитывает доступную часть источника; инкрементальная обработка должна отдельно учитывать поздние данные.
- API-ключ требуется для записи и ручного rollup, чтение доступно без ключа. Параметр `level` ограничен четырьмя значениями; максимум ответа — 20 000 строк. Интерфейс загружает до 5 000 строк за запрос.
- `scripts/generate_measurements.py` воспроизводит синтетический опыт и расчёт объёма; `scripts/verify_report_calculations.py` проверяет AHP и пример неполного часа. SQL-замеры в `evaluate_score.py` относятся к базе, указанной в `DATABASE_URL`, а не к NumPy-модели.

## Структура

`src/app/` — сервер, модели, роутеры, интерфейс; `tests/` — интеграционные тесты; `scripts/` — демоданные, расчёты и сборка отчёта; `measurements/` — модельные и проверочные данные; `docs/` — пояснительная записка и скриншоты.
