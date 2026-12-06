# Runbook — guestbook

Инструкции для дежурного: что делать, когда сервис сломался.
Каждый шаг — готовая команда, выполнять по порядку.

**Секретов в документе нет.** Пароли лежат в `.env` на сервере, сюда их не копировать.

Где смотреть:

- дашборд RED: http://localhost:3000 → Dashboards → RED
- алерты: http://localhost:9090/alerts
- Alertmanager: http://localhost:9093
- логи: `docker compose logs --tail=50 app`

## Алерт ServiceDown

Prometheus больше минуты не может опросить `/metrics`: сервис упал или не отвечает.
Действуй по разделу «Сервис не отвечает».

## Алерт HighErrorRate

Больше 5% ответов за минуту — ошибки 5xx.

1. Какие эндпоинты отдают ошибки: дашборд RED, панель Rate (видно `path` и `status`).
2. Готова ли база: `curl -i http://localhost:8000/ready`.
   503 → раздел «База недоступна».
3. Ошибки в логах:

       docker compose logs --tail=200 app | grep -E '"status": 5[0-9]{2}'

4. Недавно был релиз → откат (шаг 5 в разделе «Сервис не отвечает»).

## База недоступна

Симптом: `/ready` отвечает 503, а `/health` — 200. В логе есть `readiness_failed`.

1. Состояние базы: `docker compose ps db`
2. Если она не running: `docker compose start db`
3. Логи базы: `docker compose logs --tail=50 db`
4. Проверка: `curl -i http://localhost:8000/ready` → 200

## Сервис не отвечает

Симптом: `/` или `/health` не отвечают, пользователи видят ошибки.

1. Жив ли сервис: `curl -i http://localhost:8000/health`
2. Запущены ли контейнеры: `docker compose ps`
   (app не running → `docker compose up -d app`)
3. Что в логах: `docker compose logs --tail=50 app`
4. Доступна ли база: `curl -i http://localhost:8000/ready`
5. Был недавно релиз? → откат на предыдущий тег. Приложение собирается
   из исходников (`build: .`), поэтому откатываем код:

       git checkout v1.2.0          # предыдущий рабочий тег
       docker compose up -d --build app
       curl -i http://localhost:8000/health

   Когда исправление готово, вернись на `main`: `git checkout main`.

## Известные ограничения

- Алерты попадают только в лог сервиса (`alert_received`): ни почты, ни мессенджера
  пока нет. Дежурный узнаёт об алерте по логу, по Prometheus или по Alertmanager.
- В метке `path` хранится настоящий URL, а не шаблон маршрута. Если запрашивать
  много несуществующих путей, число серий в Prometheus будет расти.
- Пароль Grafana задаётся при первом запуске. Если потом поменять `GRAFANA_PASSWORD`
  в `.env`, он не применится, пока не удалить том `grafana_data`.
