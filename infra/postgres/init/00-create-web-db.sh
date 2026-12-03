#!/bin/sh
# Dijalankan otomatis oleh image Postgres saat volume pertama kali dibuat.
# POSTGRES_DB (senta_kb) dibuat oleh image; di sini kita tambah database web.
set -eu

DB_NAME="${WEB_DB_NAME:-senta_web}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
SELECT 'CREATE DATABASE "$DB_NAME" OWNER "$POSTGRES_USER"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$DB_NAME')\gexec
SQL

echo "✅ database $DB_NAME siap"
