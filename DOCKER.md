# Запуск в Docker

Проект состоит из двух частей: FastAPI-приложение и локальная Ollama. В
`docker-compose.yml` они поднимаются вместе.

Приложение намеренно обращается к Ollama только по `127.0.0.1` (защита от
отправки логов на удалённый сервер в `app/config.py`). Поэтому сервис `app`
использует `network_mode: "service:ollama"` — оба контейнера делят сетевой
namespace, и `127.0.0.1:11434` внутри `app` указывает на Ollama. Порт
приложения `8000` по этой же причине опубликован на сервисе `ollama`.

## Быстрый старт

```bash
# 1. Собрать и запустить приложение + Ollama
docker compose up -d --build

# 2. Один раз скачать модели (иначе первый анализ вернёт ошибку)
docker compose --profile init up ollama-init

# 3. Открыть приложение
#    http://127.0.0.1:8000/
```

Проверка состояния:

```bash
docker compose ps
docker compose logs -f app
```

Остановка:

```bash
docker compose down          # контейнеры
docker compose down -v       # вместе с моделями и кэшем RAG
```

## Переменные окружения

Compose читает `.env` из каталога проекта (стандартное поведение Docker
Compose) и подставляет значения в `${...}`. Секреты (`GITHUB_TOKEN`) в образ
не копируются — `.env` исключён через `.dockerignore`.

Основные переменные:

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `APP_PORT` | `8000` | Порт веб-интерфейса на хосте |
| `OLLAMA_MODEL` | `qwen3:8b` | Чат-модель |
| `RAG_EMBEDDING_MODEL` | `bge-m3:latest` | Модель эмбеддингов для RAG |
| `RAG_VECTOR_ENABLED` | `true` | Векторный поиск (иначе только BM25) |
| `DIRECTUM_DOCS_HOST` | `../rx262` | Папка со справкой на хосте |
| `LOG_SHARE_PATH` | `/logs` | Путь к логам, доступный внутри контейнера |
| `GITHUB_TOKEN` / `GITHUB_REPOSITORY` | — | Необязательная интеграция с GitHub |

## Справка Directum RX и RAG

HTML-справка монтируется в `/docs` только для чтения. Индекс RAG строится
один раз и хранится в томе `app-data`:

```bash
docker compose exec app python -m tools.index_documentation
```

Проверка поиска:

```bash
docker compose exec app python -m tools.index_documentation --query "RabbitMQ connection refused"
```

Если `DIRECTUM_DOCS_HOST` указывает на несуществующую папку, поиск по
документации просто вернёт «совпадений нет», а анализ логов продолжит работать.

## Логи из сетевой папки Windows

Путь вида `\\192.168.240.2\Logs` недоступен Linux-контейнеру напрямую.
По умолчанию `LOG_SHARE_PATH=/logs` — это пустой каталог внутри образа
(раздел покажет «логов нет»). Смонтируйте туда реальный каталог:

```yaml
    volumes:
      - "/path/to/logs:/logs:ro"
```

Если на Windows-хосте сетевой диск уже подключён как `Z:\Logs`, Docker Desktop
обычно пробрасывает его как `/run/desktop/mnt/host/z/Logs`. Надёжнее всего
смонтировать SMB-ресурс внутри compose отдельным томом (требуются учётные
данные и права `SYS_ADMIN`) либо использовать CIFS-монтирование на Linux-хосте.

Для загрузки отдельных логов через веб-интерфейс сетевой доступ не нужен.

## GPU (NVIDIA)

Раскомментируйте блок `deploy` у сервиса `ollama` в `docker-compose.yml`.
Требуются драйвер NVIDIA и `nvidia-container-toolkit` (на Windows — WSL2 с
поддержкой GPU). Без GPU Ollama работает на CPU, но медленнее.

## Проверка без запуска

```bash
docker compose config --quiet   # валидация compose-файла
docker build -t ai-checks-log:local .
```
