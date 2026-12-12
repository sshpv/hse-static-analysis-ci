"""Собирает markdown-отчёт (фактическая часть) из логов ci/run_check.sh."""

import os
import platform
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

REPORT_DIR = Path(os.environ.get("REPORT_DIR", "reports"))
REPORT_FILE = REPORT_DIR / "static-analysis-report.md"

# Порядок и названия шагов цепочки. id совпадают с первым аргументом
# ci/run_check.sh в .github/workflows/static-analysis.yml.
STEPS = [
    ("01-black", "1. black: проверка форматирования"),
    ("02-flake8", "2. flake8: стиль и базовые ошибки"),
    ("03-cognitive", "3. flake8-cognitive-complexity: когнитивная сложность"),
    ("04-pyrefly", "4. pyrefly: статическая типизация"),
    ("05-vulture", "5. vulture: мёртвый код в src"),
    ("06-bandit", "6. bandit: уязвимости в src"),
    ("07-vulture-tests", "Доп. vulture: анализ tests/"),
    ("08-bandit-tests", "Доп. bandit: анализ tests/"),
    ("09-pytest", "pytest: unit, интеграционные и системные тесты"),
]

TOOLS = [
    "black",
    "flake8",
    "flake8-cognitive-complexity",
    "pyrefly",
    "vulture",
    "bandit",
    "pytest",
]


def read_status() -> dict[str, tuple[int, int, str]]:
    status_file = REPORT_DIR / "status.tsv"
    result: dict[str, tuple[int, int, str]] = {}
    if not status_file.exists():
        return result
    for line in status_file.read_text(encoding="utf-8").splitlines():
        step_id, code, duration, command = line.split("\t", 3)
        result[step_id] = (int(code), int(duration), command)
    return result


def tool_versions() -> list[str]:
    lines = []
    for tool in TOOLS:
        try:
            version = metadata.version(tool)
        except metadata.PackageNotFoundError:
            version = "не установлен"
        lines.append(f"| {tool} | {version} |")
    return lines


def run_url() -> str:
    env = os.environ
    if not env.get("GITHUB_RUN_ID"):
        return ""
    server = env.get("GITHUB_SERVER_URL", "https://github.com")
    repo = env.get("GITHUB_REPOSITORY", "")
    return f"{server}/{repo}/actions/runs/{env['GITHUB_RUN_ID']}"


def header() -> list[str]:
    env = os.environ
    out = ["# Отчёт статического анализа (фактическая часть)", ""]
    out.append(f"- Дата: {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC")
    out.append(f"- Репозиторий: {env.get('GITHUB_REPOSITORY', 'локальный запуск')}")
    out.append(f"- Ветка/ref: {env.get('GITHUB_REF', '-')}")
    out.append(f"- Коммит: {env.get('GITHUB_SHA', '-')}")
    url = run_url()
    if url:
        out.append(f"- Запуск: {url}")
    out.append(f"- Python: {platform.python_version()}")
    return out + [""]


def summary(status: dict[str, tuple[int, int, str]]) -> list[str]:
    out = ["## Сводка", "", "| Шаг | Статус | Код возврата | Время, с |"]
    out.append("|---|---|---|---|")
    for step_id, title in STEPS:
        if step_id not in status:
            out.append(f"| {title} | не запускался | - | - |")
            continue
        code, duration, _ = status[step_id]
        mark = "OK" if code == 0 else "FAIL"
        out.append(f"| {title} | {mark} | {code} | {duration} |")
    all_ok = all(status.get(step_id, (1, 0, ""))[0] == 0 for step_id, _ in STEPS)
    verdict = "все шаги завершились с кодом 0" if all_ok else "есть ошибки"
    return out + ["", f"Итог: {verdict}.", ""]


def step_details(step_id: str, title: str, status: dict) -> list[str]:
    out = ["", f"### {title}", ""]
    if step_id not in status:
        return out + ["Шаг не запускался (остановлено на предыдущей ошибке)."]
    code, _, command = status[step_id]
    out += [f"Команда: `{command}`", "", f"Код возврата: {code}", ""]
    log = REPORT_DIR / "logs" / f"{step_id}.log"
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    return out + ["~~~~text", text.rstrip(), "~~~~"]


def main() -> int:
    status = read_status()
    out = header() + summary(status)
    out += ["## Версии инструментов", "", "| Пакет | Версия |", "|---|---|"]
    out += tool_versions()
    out += ["", "## Вывод каждой проверки"]
    for step_id, title in STEPS:
        out += step_details(step_id, title, status)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Report written to {REPORT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
