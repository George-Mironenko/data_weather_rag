Weather Text-to-SQL

Сервис, который превращает вопрос на естественном языке в SQL-запрос к погодным данным в S3, выполняет его в DuckDB и возвращает результат в чат.
Что это

Weather Text-to-SQL — это связка из двух сервисов:

    weather-api — FastAPI-приложение. Принимает вопрос, отправляет его удалённой LLM (Groq), получает SQL, проверяет его безопасность, выполняет в DuckDB и возвращает данные.

    weather-webui — Open WebUI. Веб-интерфейс чата, в котором пользователь задаёт вопрос и видит ответ.

Схема работы:
text

Пользователь → Open WebUI → weather-api → Groq (генерация SQL)
                                      ↓
                              DuckDB → S3 (Parquet)
                                      ↓
                              ответ с SQL и данными → чат

Что он делает

    Пользователь пишет вопрос в чат, например: «Какая средняя температура была в Москве в марте 2021?»

    weather-api отправляет вопрос и системный промпт в удалённую модель (Groq).

    Модель возвращает только SQL-запрос для DuckDB.

    Сервис проверяет, что SQL безопасен (только SELECT / WITH), и выполняет его.

    DuckDB читает Parquet-файлы из S3 и возвращает результат.

    В чат возвращается сгенерированный SQL и данные.

Если модель сгенерировала невалидный или небезопасный SQL — сервис делает до 3 попыток, передавая модели контекст предыдущих ошибок.
Для чего это

Учебный проект: демонстрация подхода Text-to-SQL на реальных погодных данных с использованием:

    удалённой LLM (Groq, OpenAI-совместимый API);

    DuckDB как аналитической СУБД;

    S3 как хранилища Parquet;

    Open WebUI как интерфейса.

Данные

Данные лежат в S3 и читаются DuckDB через read_parquet:
sql

read_parquet('s3://weather-data/raw/open-meteo/city=*/data.parquet', hive_partitioning=true)

Колонки
Колонка	Тип	Описание
time	DATE	Дата наблюдения
temperature_2m_max	DOUBLE	Максимальная температура
temperature_2m_min	DOUBLE	Минимальная температура
precipitation_sum	DOUBLE	Сумма осадков
wind_speed_10m_max	DOUBLE	Максимальная скорость ветра
city	VARCHAR	Название города (Hive partition)
Период данных

С 2021 года по ноябрь 2026 года.
Города

В колонке city названия городов хранятся строго на английском. Если пользователь спрашивает про город на русском, модель обязана использовать английское название в SQL.

Доступные города (использовать только их):
Русское название	В базе данных
Челябинск	Chelyabinsk
Калининград	Kaliningrad
Краснодар	Krasnodar
Магадан	Magadan
Москва	Moscow
Мурманск	Murmansk
Новосибирск	Novosibirsk
Омск	Omsk
Санкт-Петербург	Saint Petersburg
Владивосток	Vladivostok
Екатеринбург	Yekaterinburg
Примеры вопросов и SQL

Вопрос: «Какая максимальная температура была в Москве в январе 2021?»
sql

SELECT MAX(temperature_2m_max)
FROM read_parquet('s3://weather-data/raw/open-meteo/city=*/data.parquet', hive_partitioning=true)
WHERE city = 'Moscow'
  AND time >= '2021-01-01'
  AND time <= '2021-01-31';

Вопрос: «Покажи погоду в Челябинске за 1 января 2021»
sql

SELECT *
FROM read_parquet('s3://weather-data/raw/open-meteo/city=*/data.parquet', hive_partitioning=true)
WHERE city = 'Chelyabinsk'
  AND time = '2021-01-01'
LIMIT 1000;

Требования для запуска

    Docker и Docker Compose

    API-ключ Groq (бесплатный тариф) — для генерации SQL

    Доступ к S3 с погодными данными (или собственный MinIO / S3-совместимое хранилище с теми же Parquet-файлами)

Подключение
1. LLM-провайдер (Groq)

Сервис обращается к удалённой модели через OpenAI-совместимый API. По умолчанию используется Groq.

    Base URL: https://api.groq.com/openai/v1

    Модель по умолчанию: openai/gpt-oss-120b

    API Key: получить в консоли Groq (https://console.groq.com/) → API Keys

В .env:
env

MODEL_BASE_URL=https://api.groq.com/openai/v1
API_MODEL=ваш_ключ_Groq
MODEL_NAME=openai/gpt-oss-120b

    На бесплатном тарифе Groq доступны openai/gpt-oss-120b и openai/gpt-oss-20b. Модели llama-3.1-8b-instant, llama-3.3-70b-versatile, qwen/qwen3.6-27b удалены и возвращают 404 model_not_found.

2. S3 / MinIO

DuckDB читает Parquet через расширение httpfs. Нужны креды и (для S3-совместимых хранилищ) endpoint.

В .env:
env

AWS_ACCESS_KEY_ID=ваш_access_key
AWS_SECRET_ACCESS_KEY=ваш_secret_key
AWS_DEFAULT_REGION=ru-central1
S3_ENDPOINT=

    Для AWS S3 — S3_ENDPOINT оставить пустым.

    Для Yandex Object Storage — S3_ENDPOINT=https://storage.yandexcloud.net, AWS_DEFAULT_REGION=ru-central1.

    Для MinIO — S3_ENDPOINT=http://minio:9000 (если MinIO в той же docker-сети) или http://host.docker.internal:9000 (если на хосте).

MinIO локально

Если нужно поднять своё S3-хранилище:
bash

docker run -d \
  --name minio \
  -p 9000:9000 -p 9001:9001 \
  -e MINIO_ROOT_USER=minioadmin \
  -e MINIO_ROOT_PASSWORD=minioadmin \
  -v minio-data:/data \
  minio/minio server /data --console-address ":9001"

Затем:

    Консоль MinIO: http://localhost:9001 (minioadmin / minioadmin)

    Создать бакет weather-data

    Загрузить Parquet-файлы по пути raw/open-meteo/city=<City>/data.parquet

    В .env указать S3_ENDPOINT=http://host.docker.internal:9000, AWS_ACCESS_KEY_ID=minioadmin, AWS_SECRET_ACCESS_KEY=minioadmin, AWS_DEFAULT_REGION=us-east-1

3. Open WebUI → weather-api

Open WebUI должен ходить в weather-api по внутреннему адресу docker-сети:
env

OPENAI_API_BASE_URL=http://api:8000/v1
OPENAI_API_KEY=not-needed
ENABLE_PERSISTENT_CONFIG=False

ENABLE_PERSISTENT_CONFIG=False нужен, чтобы Open WebUI при каждом запуске брал значения из переменных окружения, а не из сохранённой в томе конфигурации.

В Open WebUI (Admin Settings → Connections) должно быть:

    OpenAI API: http://api:8000/v1 — ON

    Ollama API: OFF (Ollama в этом пайплайне не используется)

Как скачать
bash

git clone <URL_репозитория>
cd data_weather_rag_prochect

Настройка

Создайте файл .env в корне проекта:
env

# Удалённая LLM (Groq, OpenAI-совместимый API)
MODEL_BASE_URL=https://api.groq.com/openai/v1
API_MODEL=ваш_ключ_Groq
MODEL_NAME=openai/gpt-oss-120b

# S3
AWS_ACCESS_KEY_ID=ваш_access_key
AWS_SECRET_ACCESS_KEY=ваш_secret_key
AWS_DEFAULT_REGION=ru-central1
S3_ENDPOINT=

# Open WebUI
OPENAI_API_BASE_URL=http://api:8000/v1
OPENAI_API_KEY=not-needed
ENABLE_PERSISTENT_CONFIG=False

# Логи
LOG_LEVEL=INFO

    Ключи API_MODEL, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY передаются автором проекта отдельно — в репозитории их нет.

Как запустить
bash

docker compose build api
docker compose up -d

Проверить, что сервисы поднялись:
bash

docker compose ps

Должны быть запущены:

    weather-api — порт 8000

    weather-webui — порт 3000

Куда переходить
Сервис	Адрес
Open WebUI (чат)	http://localhost:3000
API (Swagger)	http://localhost:8000/docs
API (health)	http://localhost:8000/health
API (список моделей)	http://localhost:8000/v1/models
Метрики	http://localhost:8000/metrics/summary
Что вводить

    Откройте http://localhost:3000.

    Зарегистрируйтесь (первый пользователь становится администратором) или войдите.

    В выпадающем списке моделей выберите weather-sql-agent.

    Напишите вопрос в чат, например:

        «Какая средняя температура была по городам в марте 2021 года?»

        «Покажи погоду в Челябинске за 1 января 2021»

        «Сколько осадков выпало в Москве в июле 2022?»

    В ответе будет сгенерированный SQL и данные из S3.

    Если в списке моделей есть my-text2sql:latest — это модель Ollama, она не используется в этом пайплайне. Выбирайте weather-sql-agent.

Как это работает
Поток запроса

    Open WebUI отправляет POST http://api:8000/v1/chat/completions с вопросом пользователя.

    weather-api (app/main.py) извлекает последнее сообщение пользователя.

    run_sql_agent (app/services/sql_agent.py) вызывает generate_sql.

    generate_sql (app/services/llm.py) отправляет system-промпт и вопрос в Groq через AsyncOpenAI.

    Модель возвращает SQL.

    clean_sql очищает ответ от markdown-обёрток.

    is_safe_sql проверяет, что SQL начинается с SELECT или WITH.

    run_query (app/db/duckdb_client.py) выполняет SQL в DuckDB с httpfs и S3-кредами.

    Результат возвращается в чат: SQL + данные (или сообщение «данных нет», если 0 строк).

Повторные попытки

Если модель вернула небезопасный SQL или DuckDB вернул ошибку — агент делает до 3 попыток, передавая модели контекст предыдущих ошибок (generate_retry_context).
Метрики

Каждый запрос записывается в logs/requests.jsonl и logs/metrics.db. Сводка доступна по GET /metrics/summary:
bash

curl http://localhost:8000/metrics/summary