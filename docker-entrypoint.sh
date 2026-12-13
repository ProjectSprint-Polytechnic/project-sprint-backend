#!/bin/sh
set -e
# Применяем миграции при каждом запуске контейнера
flask db upgrade
# SEED=1 — заполнить пустую базу тестовыми данными (если уже заполнена — пропускаем)
if [ "$SEED" = "1" ]; then
  flask seed --if-empty
  flask extend-demo-hours
fi
exec "$@"
