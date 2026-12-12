#!/usr/bin/env bash
# Запускает одну проверку цепочки, сохраняет её консольный вывод и код возврата
# для отчёта и завершается с тем же кодом, что и сама проверка.
#
# Использование: ci/run_check.sh <id> <команда> [аргументы...]
set -uo pipefail

if [ "$#" -lt 2 ]; then
    echo "usage: $0 <id> <command> [args...]" >&2
    exit 2
fi

step_id="$1"
shift

report_dir="${REPORT_DIR:-reports}"
mkdir -p "$report_dir/logs"
log_file="$report_dir/logs/$step_id.log"

started=$(date +%s)
echo "\$ $*" | tee "$log_file"
"$@" 2>&1 | tee -a "$log_file"
exit_code=${PIPESTATUS[0]}
finished=$(date +%s)

# id, код возврата, длительность в секундах, команда
printf '%s\t%s\t%s\t%s\n' "$step_id" "$exit_code" "$((finished - started))" "$*" \
    >> "$report_dir/status.tsv"

exit "$exit_code"
