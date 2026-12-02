#!/bin/bash
# Import the Amharic course-content translations into an environment.
#
#   ./scripts/apply-content-translations.sh <dev|staging|prod> [--overwrite] [--dry-run]
#
# Reads backend/content-translations/am.json (produced from
# lms.lms.content_i18n.export_content and translated). Import only fills EMPTY
# *_am fields unless --overwrite is given, and skips entries whose English
# source changed since translation (reported as "stale"). Safe to re-run —
# e.g. after scripts/sync-prod-courses.sh replaces staging/dev content.
set -e

ENV_ARG="${1:?Usage: $(basename "$0") <dev|staging|prod> [--overwrite] [--dry-run]}"
shift
OVERWRITE=0; DRY_RUN=0
for a in "$@"; do
  case "$a" in
    --overwrite) OVERWRITE=1 ;;
    --dry-run) DRY_RUN=1 ;;
    *) echo "Unknown option: $a" >&2; exit 1 ;;
  esac
done

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${REPO_DIR}/backend/content-translations/am.json"
[ -f "$SRC" ] || { echo "ERROR: $SRC not found" >&2; exit 1; }
KWARGS="{\"path\": \"/tmp/deltaspmu-am.json\", \"overwrite\": ${OVERWRITE}, \"dry_run\": ${DRY_RUN}}"

if [ "$ENV_ARG" = "dev" ]; then
  COMPOSE="docker compose -f ${REPO_DIR}/dev/docker-compose.yml"
  $COMPOSE exec -T frappe bash -lc "
    set -e
    cp /repo/backend/content-translations/am.json /tmp/deltaspmu-am.json
    cd /workspace/frappe-bench
    bench --site lms.localhost execute lms.lms.content_i18n.setup_content_translation_fields
    bench --site lms.localhost execute lms.lms.content_i18n.import_translations --kwargs '${KWARGS}'
  "
  exit 0
fi

source "${REPO_DIR}/scripts/lib/load-env.sh" "$ENV_ARG"
echo "==> Importing Amharic content into ${ENV_NAME} (${FRAPPE_SITE})..."
scp "$SRC" "${EC2_HOST}:/tmp/deltaspmu-am.json"
ssh "${EC2_HOST}" "sudo chmod 644 /tmp/deltaspmu-am.json && sudo -u frappe bash -lc 'cd ${BENCH_DIR} && ${BENCH_BIN} --site ${FRAPPE_SITE} execute lms.lms.content_i18n.import_translations --kwargs '\''${KWARGS}'\'''"
echo "==> Done."
