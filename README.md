# guestbook

Гостевая книга на FastAPI: можно оставить сообщение и посмотреть все оставленные.
Данные хранятся в PostgreSQL.

Сервис наблюдаемый: пишет структурированные логи, отдаёт RED-метрики,
показывает их на дашборде Grafana и сам принимает алерты от Alertmanager.

## Эндпоинты

- `GET /` — приветствие
- `GET /health` — liveness: процесс жив и отвечает (базу не трогает)
- `GET /ready` — readiness: `SELECT 1` к PostgreSQL с таймаутом 2 с;
  `200 {"status":"ready"}` или `503 {"detail":"not ready"}`, если база недоступна
- `GET /metrics` — метрики в формате Prometheus
- `GET /messages` — список сообщений (новые сверху)
- `POST /messages` — добавить сообщение: `{"author": "...", "text": "..."}`
- `POST /alerts/webhook` — приёмник уведомлений Alertmanager

## Запуск

    cp .env.example .env      # задать свои пароли: POSTGRES_PASSWORD, GRAFANA_PASSWORD
    docker compose up -d --build
    curl http://localhost:8000/health

Поднимаются пять сервисов:

| Сервис       | Адрес                  | Назначение                                   |
|--------------|------------------------|----------------------------------------------|
| app          | http://localhost:8000  | гостевая книга                               |
| db           | (только внутри сети)   | PostgreSQL 16                                |
| prometheus   | http://localhost:9090  | сбор метрик (раз в 5 с) и правила алертов    |
| grafana      | http://localhost:3000  | дашборд RED; вход `admin` / `GRAFANA_PASSWORD` |
| alertmanager | http://localhost:9093  | маршрутизация алертов в `/alerts/webhook`    |

## Наблюдаемость

### Логи

JSON через structlog, одна строка на каждый HTTP-запрос (middleware):

    {"method": "GET", "path": "/ready", "status": 200, "duration_ms": 6.1,
     "event": "http_request", "level": "info", "timestamp": "..."}

Другие события: `readiness_failed` (база недоступна), `alert_received`
(пришёл алерт). Пароли и строка подключения к базе в лог не попадают.

    docker compose logs -f app

### Метрики

- `http_requests_total{method, path, status}` — счётчик запросов (Rate, Errors)
- `http_request_duration_seconds{method, path}` — гистограмма времени ответа (Duration)

### Дашборд

Grafana настраивается автоматически через provisioning
([grafana/provisioning/](grafana/provisioning/)): источник данных Prometheus
и дашборд **RED** из трёх панелей — Rate, Errors (доля 5xx), Duration (p95).

### Алерты

Правила — в [alert_rules.yml](alert_rules.yml):

| Алерт           | Условие                                  | Ждёт   |
|-----------------|------------------------------------------|--------|
| `ServiceDown`   | Prometheus не может опросить `/metrics`  | 1 мин  |
| `HighErrorRate` | доля ответов 5xx за минуту больше 5%     | 30 с   |

Alertmanager ([alertmanager.yml](alertmanager.yml)) отправляет и срабатывание,
и восстановление на `POST /alerts/webhook`. Сервис пишет каждое уведомление в лог
как `alert_received`.

## Проверка алертинга (приёмочный тест)

    docker compose up -d --build
    curl -i http://localhost:8000/ready       # 200
    docker compose stop db
    curl -i http://localhost:8000/ready       # 503
    curl -i http://localhost:8000/health      # 200: liveness не зависит от базы
    k6 run load-test.js                       # 10 VU, 1 мин 45 с запросов к /ready

Примерно через минуту:

- http://localhost:9090/alerts — `HighErrorRate` в состоянии **FIRING**;
- `docker compose logs app | grep alert_received` — строка со `"status": "firing"`;
- на дашборде RED панель Errors поднимается почти до 100%.

Вернуть базу: `docker compose start db`. Через 1–2 минуты в логе появится
`alert_received` со `"status": "resolved"`.

## Результаты приёмочного теста

Прогон от 2026-12-06 (время на скриншотах — UTC и местное).

**1. Подняты все пять сервисов**

![docker compose ps](docs/screenshots/01-compose-ps.png)

**2. Prometheus опрашивает сервис: target `guestbook` в состоянии UP**

![Prometheus targets](docs/screenshots/02-prometheus-target-up.png)

**3. База работает: `/health` и `/ready` отвечают 200**

![health и ready 200](docs/screenshots/03-health-ready-200.png)

**4. База остановлена: `/ready` отвечает 503, `/health` по-прежнему 200**

![stop db, ready 503](docs/screenshots/04-stop-db-ready-503.png)

**5. k6 даёт управляемую нагрузку: 10 VU, 1 мин 45 с, запросы к `/ready`**

![k6 run](docs/screenshots/05-k6-run.png)

![k6 results](docs/screenshots/06-k6-results.png)

`http_req_failed 100%` — так и задумано: при остановленной базе каждый ответ 503,
k6 считает это ошибкой. Проверка «ответ 200 или 503» проходит на 100%.

**6. Правило `HighErrorRate` в Prometheus в состоянии FIRING**

![Prometheus alert firing](docs/screenshots/07-prometheus-alert-firing.png)

**7. Alertmanager доставил алерт в сервис: в логе `alert_received`**

![alert_received в логе](docs/screenshots/08-alert-received-log.png)

**8. Дашборд RED во время нагрузки: доля ошибок почти 100%**

![Grafana RED](docs/screenshots/09-grafana-red-dashboard.png)

## Разработка

    uv sync
    uv run ruff check .
    uv run pytest

## CI/CD

- каждый пуш: линтер и тесты
- пуш в `main`: образ `ghcr.io/ira-ivaa/guestbook-workshop:latest`
- git-тег `vX.Y.Z`: образ `ghcr.io/ira-ivaa/guestbook-workshop:X.Y.Z`

## Релиз

    git tag -a vX.Y.Z -m "vX.Y.Z"
    git push origin vX.Y.Z

Изменения описываются в [CHANGELOG.md](CHANGELOG.md).

## Если что-то сломалось

См. [RUNBOOK.md](RUNBOOK.md).
