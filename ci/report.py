"""Формирование markdown-отчёта о статическом анализе (фактическая часть).

python ci/report.py run "<название шага>" -- <команда> [аргументы...]
    Выполняет команду, печатает её вывод в консоль, сохраняет вывод
    и код возврата в каталог отчёта и завершается с тем же кодом.

python ci/report.py finalize
    Собирает все сохранённые шаги в единый файл REPORT_FILE.
"""

import json
import os
import shlex
import subprocess  # nosec B404
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPORT_DIR = Path(os.environ.get("REPORT_DIR", "reports"))
REPORT_FILE = Path(os.environ.get("REPORT_FILE", "static-analysis-report.md"))
FENCE = "~~~~"


def run_step(title: str, command: list[str]) -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    index = len(list(REPORT_DIR.glob("*.json"))) + 1
    started = time.monotonic()
    # Команды задаются только в workflow/локальном скрипте, не извне
    completed = subprocess.run(  # nosec B603
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    elapsed = time.monotonic() - started
    sys.stdout.write(completed.stdout)
    step = {
        "title": title,
        "command": shlex.join(command),
        "code": completed.returncode,
        "seconds": round(elapsed, 2),
        "output": completed.stdout.rstrip() or "(нет вывода)",
    }
    path = REPORT_DIR / f"{index:02d}.json"
    path.write_text(json.dumps(step, ensure_ascii=False), encoding="utf-8")
    return completed.returncode


def _status(code: int) -> str:
    return "✅ OK" if code == 0 else f"❌ FAIL ({code})"


def finalize() -> int:
    steps = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(REPORT_DIR.glob("*.json"))
    ]
    env = os.environ
    lines = [
        "# Отчёт о статическом анализе (фактическая часть)",
        "",
        f"- Дата: {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC",
        f"- Репозиторий: {env.get('GITHUB_REPOSITORY', 'локальный запуск')}",
        f"- Коммит: `{env.get('GITHUB_SHA', 'n/a')}`",
        f"- Событие: {env.get('GITHUB_EVENT_NAME', 'n/a')}",
        f"- Python: {sys.version.split()[0]}",
        "",
        "## Сводка",
        "",
        "| # | Шаг | Команда | Результат | Время, с |",
        "|---|-----|---------|-----------|----------|",
    ]
    for i, step in enumerate(steps, 1):
        lines.append(
            f"| {i} | {step['title']} | `{step['command']}` "
            f"| {_status(step['code'])} | {step['seconds']} |"
        )
    failed = [s for s in steps if s["code"] != 0]
    lines += [
        "",
        f"**Итог:** {len(steps) - len(failed)} из {len(steps)} шагов успешно.",
        "",
    ]
    for i, step in enumerate(steps, 1):
        lines += [
            f"## {i}. {step['title']}",
            "",
            f"- Команда: `{step['command']}`",
            f"- Код возврата: **{step['code']}** — {_status(step['code'])}",
            "",
            "<details open><summary>Консольный вывод</summary>",
            "",
            f"{FENCE}text",
            step["output"],
            FENCE,
            "",
            "</details>",
            "",
        ]
    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report written to {REPORT_FILE} ({len(steps)} steps)")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 4 and argv[1] == "run" and argv[3] == "--":
        return run_step(argv[2], argv[4:])
    if len(argv) == 2 and argv[1] == "finalize":
        return finalize()
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
