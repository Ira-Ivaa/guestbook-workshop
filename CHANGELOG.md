# Changelog

Все заметные изменения проекта документируются в этом файле.
Формат основан на Keep a Changelog, проект следует семантическому
версионированию.

## [Unreleased]

## [1.3.0] - 2026-12-06

### Added

- Эндпоинт /ready: проверка PostgreSQL с таймаутом, 503 при недоступной базе
- Структурированные JSON-логи (structlog) на каждый запрос, с duration_ms
- RED-метрики на /metrics: http_requests_total и http_request_duration_seconds
- Prometheus, Grafana и Alertmanager в compose.yaml
- Grafana provisioning: источник данных Prometheus и дашборд RED
- Правила алертов ServiceDown и HighErrorRate (alert_rules.yml)
- Эндпоинт /alerts/webhook: приём уведомлений Alertmanager и запись в лог
- k6-сценарий load-test.js, который вызывает HighErrorRate

### Changed

- /health стал liveness-проверкой и отвечает {"status": "alive"}
- compose.yaml собирает образ приложения из исходников (build: .)
- Текстовые access-логи uvicorn отключены (--no-access-log)

## [1.2.0] - 2026-10-29

### Added

- RUNBOOK.md: порядок действий, если сервис не отвечает
- README с описанием запуска, CI/CD и релизов

### Changed

- compose.yaml запускает релизный образ из GHCR

## [1.1.0] - 2026-10-29

### Added

- Поле version в ответе эндпоинта /

## [1.0.0] - 2026-10-29

### Added

- Эндпоинты /, /health, /messages
- CI: линтер и тесты на каждый пуш
- CD: публикация образа latest в GHCR при пуше в main
- Сборка образа с версией по git-тегу vX.Y.Z
