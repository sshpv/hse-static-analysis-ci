# HomeTask 6: статический анализ и CI

Python-клиент банковского сервера (`src/ru/hse`) с тестами (`tests/`) и цепочкой
статических проверок в GitHub Actions.

- Workflow: `.github/workflows/static-analysis.yml` (запускается на push и pull_request).
- Фактический отчёт: формируется в каждом запуске, artifact `static-analysis-report`
  и Job Summary запуска.
- Аналитический отчёт: [REPORT.md](REPORT.md).
- Логи до и после исправлений: `docs/logs/`.
- Ссылка на репозиторий: `GitHubURL.txt`.
