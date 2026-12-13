# ProjectSprint Mobile · Backend

Сервер студенческого трекера проектов. Flask обрабатывает запросы интерфейса, проверяет права участников и сохраняет данные в PostgreSQL. Вложения хранятся отдельно от базы.

[Запустить приложение с фронтендом](https://github.com/ProjectSprint-Polytechnic/project-sprint-frontend#readme) · [Справочник REST API](docs/api.md) · [Роли и проверка сценариев](https://github.com/ProjectSprint-Polytechnic/project-sprint-frontend/blob/main/docs/guide.md)

## Запустить API и PostgreSQL

Для отдельного сервера нужны Git и Docker с Compose.

```sh
git clone https://github.com/ProjectSprint-Polytechnic/project-sprint-backend.git
cd project-sprint-backend
docker compose up --build -d
docker compose logs -f api
```

После запуска API выйдите из просмотра логов сочетанием Ctrl+C. Откройте [проверку состояния](http://localhost:5001/api/health) или выполните `curl -fsS http://localhost:5001/api/health`. Ответ `{"status":"ok"}` означает, что сервер подключился к базе.

Этот Compose предназначен для локальной разработки. Он открывает порт 5001 для API и 5432 для PostgreSQL. Если запущен весь стек из [project-sprint-frontend](https://github.com/ProjectSprint-Polytechnic/project-sprint-frontend), обращайтесь к `/api` на порту фронтенда. У двух конфигураций разные тома базы данных.

## Демонстрационные данные

Контейнер применяет миграции при старте. По умолчанию `SEED=1` заполняет пустую базу. Чтобы запустить сервер без примеров, задайте `SEED=0` в `.env` до первого запуска. Уже созданные записи при этом сохраняются.

| Логин | Что проверить |
| --- | --- |
| `ivan` | Руководитель. Создаёт проекты и назначает куратора |
| `elizaveta` | Куратор ProjectSprint Mobile в новом демо. Управляет задачами и чатом этого проекта |
| `alisa` | Студент. Видит доску, работает со своими задачами, отправляет отчёты |
| `mark`, `artemiy` | Преподаватели с правами руководителя |
| `roman`, `andrey`, `olga`, `dmitry` | Другие участники для проверки совместной работы |

Общий пароль демоаккаунтов задан в константе `PASSWORD` в [app/seed.py](app/seed.py). На новом стенде у проекта 12 задач, из них 8 выполнены. Имена, задачи и часы в примере условные.

Деможурнал заполнен по 30 декабря 2026 года. Будущие часы появятся в статистике только с наступлением соответствующего дня. На реальные записи после 30 декабря ограничение не распространяется.

При `SEED=1` команда `flask extend-demo-hours` также проверяет старый образец ProjectSprint по названию, описанию и составу команды. Она дополняет журнал после последней записи, сохраняя прежние задачи, проценты и назначения. На заполненной базе назначьте куратора через «Проекты» → «Подробнее» → «Редактировать». При обновлении существующие тимлиды сохраняют свои права.

## Разработка без Docker

Нужны Python 3.11 или новее и PostgreSQL 14 или новее. Создайте отдельные базы для приложения и тестов. Если локальный пользователь PostgreSQL может создавать базы, подойдут следующие команды.

```sh
createdb politech
createdb politech_test
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

В `.env` укажите адреса обеих баз и свои ключи. Для `DATABASE_URL` и `TEST_DATABASE_URL` используйте формат `postgresql+psycopg://user:password@host:port/dbname`. Не добавляйте `.env` в Git.

```sh
flask db upgrade
flask seed --if-empty
flask run --port 5001
```

Пропустите команду `flask seed --if-empty`, если примеры не нужны. Для запуска Vite с этим сервером достаточно `npm ci` и `npm run dev` в каталоге фронтенда.

## Настройки

| Переменная | Назначение |
| --- | --- |
| `DATABASE_URL`, `TEST_DATABASE_URL` | Рабочая и отдельная тестовая базы |
| `SECRET_KEY`, `JWT_SECRET_KEY` | Ключи Flask и подписи токенов. Перед запуском с рабочими данными замените локальные значения |
| `JWT_ACCESS_HOURS`, `JWT_REFRESH_DAYS` | Время жизни токенов. По умолчанию 12 часов и 30 дней |
| `APP_TIMEZONE` | Часовой пояс дат и статистики. По умолчанию `Europe/Moscow` |
| `CORS_ORIGINS` | Разрешённые адреса интерфейса через запятую |
| `UPLOAD_FOLDER`, `MAX_UPLOAD_MB` | Каталог вложений и ограничение размера запроса. По умолчанию 20 МБ |
| `SEED` | Заполнение демо при запуске контейнера |

Значения для локального Python перечислены в [.env.example](.env.example). Для контейнеров проверьте секцию `environment` того файла Compose, из которого запускаете сервис.

## Тесты и миграции

**Тесты пересоздают таблицы в `TEST_DATABASE_URL`.** Перед запуском проверьте, что этот адрес ведёт в отдельную тестовую базу.

```sh
python -m pytest -q
flask db check
```

Первая команда проверяет API на PostgreSQL. Вторая сравнивает модели с текущей схемой после `flask db upgrade`. Для обновления локального контейнера запустите `docker compose up --build -d` из прежнего каталога. Перед обновлением рабочего стенда сохраните копию базы и тома вложений.

## Структура

| Путь | Содержимое |
| --- | --- |
| [app/api](app/api) | Маршруты по разделам приложения |
| [app/models.py](app/models.py) | Модели SQLAlchemy и поля ответов |
| [app/utils.py](app/utils.py) | Проверки прав, входных данных и обработка ошибок |
| [app/seed.py](app/seed.py) | Команды для демостенда |
| [migrations/versions](migrations/versions) | Изменения схемы Alembic |
| [tests](tests) | Сценарии pytest |
| [docs/politech-insomnia.json](docs/politech-insomnia.json) | Коллекция запросов для Insomnia |
