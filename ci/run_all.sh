#!/usr/bin/env bash
# Локальный запуск той же цепочки, что и в GitHub Actions.
# Останавливается на первой ошибке (строгая последовательность).
set -euo pipefail
cd "$(dirname "$0")/.."
export REPORT_DIR="${REPORT_DIR:-reports}" REPORT_FILE="${REPORT_FILE:-static-analysis-report.md}"
rm -rf "$REPORT_DIR"
R="python ci/report.py run"
trap 'python ci/report.py finalize' EXIT
$R "1. black (форматирование)" -- black --check --diff src tests
$R "2. flake8 (стиль и базовые ошибки)" -- flake8 src --extend-ignore=CCR001
$R "3. flake8-cognitive-complexity" -- flake8 src --select=CCR001 --max-cognitive-complexity=7
$R "4. pyrefly (типизация)" -- pyrefly check
$R "5. vulture (мёртвый код, src)" -- vulture src
$R "6. bandit (уязвимости, src)" -- bandit -r src
$R "Доп. — vulture (tests)" -- vulture tests
$R "Доп. — bandit (tests)" -- bandit -r tests
$R "Unit-тесты (pytest)" -- pytest -v ${PYTEST_ARGS:-}
$R "Повторно — black + flake8 после всех шагов" -- sh -c "black --check src tests && flake8 src --extend-ignore=CCR001"
