#!/usr/bin/env bash
# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
# lib/db.sh -- guarded MariaDB status, listing, and creation helpers.
. "$(/usr/bin/dirname -- "${BASH_SOURCE[0]}")/common.sh"
. "$(/usr/bin/dirname -- "${BASH_SOURCE[0]}")/exec.sh"
. "$(/usr/bin/dirname -- "${BASH_SOURCE[0]}")/validate.sh"

sa_db_validate_name() {
    local name=${1:-} lower
    sa_validate_db_name "$name" || return $?
    lower=${name,,}
    case "$lower" in
        mysql|sys|performance_schema|information_schema)
            echo "db: system database names are reserved" >&2
            return 64 ;;
    esac
}

_sa_db_defaults_ok() {
    local file=${SA_MYSQL_DEFAULTS_FILE:-} mode owner resolved
    [[ $file == /* && $file != *..* ]] && [ -f "$file" ] && [ ! -L "$file" ] && [ -r "$file" ] || return 1
    resolved=$(/usr/bin/realpath -e -- "$file" 2>/dev/null) || return 1
    [[ $resolved == "$file" ]] || return 1
    read -r mode owner < <(/usr/bin/stat -c '%a %u' -- "$file" 2>/dev/null) || return 1
    [[ ( $mode == 400 || $mode == 600 ) && $owner == "$(/usr/bin/id -u)" ]]
}

_sa_db_client_available() { [ -x /usr/bin/mysql ] || [ -x /usr/bin/mariadb ]; }

_sa_db_require_client() {
    _sa_db_defaults_ok || {
        echo "db: SA_MYSQL_DEFAULTS_FILE must be a regular non-symlink file owned by this user with mode 400 or 600" >&2
        return 64
    }
    _sa_db_client_available || {
        echo "db: mysql client is not installed" >&2
        return 69
    }
}

# sa_db_status -- read-only server and authenticated-account diagnostics.
sa_db_status() {
    local result version account
    _sa_db_require_client || return $?
    result=$(sa_exec mysql -- --defaults-extra-file="$SA_MYSQL_DEFAULTS_FILE" --batch --skip-column-names --execute='SELECT VERSION(), CURRENT_USER();') || {
        echo "db: connection or status query failed" >&2
        return 1
    }
    IFS=$'\t' read -r version account <<< "$result"
    [ -n "$version" ] && [ -n "$account" ] || {
        echo "db: server returned an incomplete status response" >&2
        return 1
    }
    printf 'server_version: %s\nauthenticated_account: %s\n' "$version" "$account"
}

# sa_db_discover -- read-only database server metadata; never changes server state.
sa_db_discover() {
    local query='SELECT @@version_comment, @@version, @@port, @@socket, @@bind_address;'
    local result comment version port socket bind_address extra
    local engine="UNKNOWN" engine_confidence="UNKNOWN"
    local distribution="UNKNOWN" distribution_confidence="UNKNOWN"
    local version_out="UNKNOWN" version_confidence="UNKNOWN"
    local port_out="UNKNOWN" port_confidence="UNKNOWN"
    local socket_out="UNKNOWN" socket_confidence="UNKNOWN"
    local bind_out="UNKNOWN" bind_confidence="UNKNOWN"
    _sa_db_require_client || return $?

    if ! result=$(sa_exec mysql -- --defaults-extra-file="$SA_MYSQL_DEFAULTS_FILE" --batch --skip-column-names --execute="$query" 2>/dev/null); then
        echo "db: discovery query failed" >&2
        return 1
    fi
    [[ -n "$result" && "$result" != *$'\n'* && "$result" != *$'\r'* ]] || {
        echo "db: invalid discovery response" >&2
        return 1
    }
    IFS=$'\034' read -r comment version port socket bind_address extra <<< "${result//$'\t'/$'\034'}"
    [[ -z "${extra:-}" ]] || { echo "db: invalid discovery response" >&2; return 1; }

    case "${comment,,}" in
        *mariadb*)
            engine="MariaDB"; engine_confidence="CONFIRMED"
            distribution="MariaDB Server"; distribution_confidence="CONFIRMED" ;;
        *percona*)
            engine="MySQL"; engine_confidence="CONFIRMED"
            distribution="Percona Server"; distribution_confidence="CONFIRMED" ;;
        *mysql*)
            engine="MySQL"; engine_confidence="CONFIRMED"
            distribution="$comment"; distribution_confidence="CONFIRMED" ;;
    esac
    if [[ "$version" =~ ^[0-9]+([.][0-9A-Za-z_-]+)*([.-][A-Za-z0-9._-]+)?$ ]]; then
        version_out="$version"; version_confidence="CONFIRMED"
    fi
    if [[ "$port" =~ ^[0-9]{1,5}$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )); then
        port_out="$port"; port_confidence="CONFIRMED"
    fi
    if [[ -n "$socket" && "$socket" != "NULL" && "$socket" != *$'\n'* && "$socket" != *$'\r'* ]]; then
        socket_out="$socket"; socket_confidence="CONFIRMED"
    fi
    if [[ -n "$bind_address" && "$bind_address" != "NULL" && "$bind_address" != *$'\n'* && "$bind_address" != *$'\r'* ]]; then
        bind_out="$bind_address"; bind_confidence="CONFIRMED"
    fi
    printf 'engine: %s\nengine_confidence: %s\ndistribution: %s\ndistribution_confidence: %s\n' "$engine" "$engine_confidence" "$distribution" "$distribution_confidence"
    printf 'version: %s\nversion_confidence: %s\nserver_port: %s\nserver_port_confidence: %s\n' "$version_out" "$version_confidence" "$port_out" "$port_confidence"
    printf 'server_socket: %s\nserver_socket_confidence: %s\nconfigured_bind_address: %s\nconfigured_bind_address_confidence: %s\n' "$socket_out" "$socket_confidence" "$bind_out" "$bind_confidence"
    printf 'actual_listener: UNKNOWN\nactual_listener_confidence: UNKNOWN\n'
}

# sa_db_list -- read-only schema inventory.
sa_db_list() {
    _sa_db_require_client || return $?
    sa_exec mysql -- --defaults-extra-file="$SA_MYSQL_DEFAULTS_FILE" --batch --skip-column-names --execute='SHOW DATABASES;'
}

# sa_db_user_list -- read-only database account inventory; never selects password hashes.
sa_db_user_list() {
    _sa_db_require_client || return $?
    sa_exec mysql -- --defaults-extra-file="$SA_MYSQL_DEFAULTS_FILE" --batch --skip-column-names --execute='SELECT User, Host FROM mysql.user ORDER BY User, Host;'
}

# sa_db_create <database-name> -- idempotent utf8mb4 database creation.
sa_db_create() {
    local name=${1:-} existing query
    sa_db_validate_name "$name" || return $?
    _sa_db_require_client || return $?
    query="SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = '$name' LIMIT 1;"
    existing=$(sa_exec mysql -- --defaults-extra-file="$SA_MYSQL_DEFAULTS_FILE" --batch --skip-column-names --execute="$query") || {
        echo "db: could not check whether database exists" >&2
        return 1
    }
    if [ "$existing" = "$name" ]; then
        printf 'database already exists: %s\n' "$name"
        return 0
    fi
    query="CREATE DATABASE IF NOT EXISTS \`$name\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    sa_exec mysql -- --defaults-extra-file="$SA_MYSQL_DEFAULTS_FILE" --batch --skip-column-names --execute="$query" || {
        echo "db: create failed for $name" >&2
        return 1
    }
    printf 'database created or already present: %s\n' "$name"
}

# Drop remains blocked until pre-drop backup and recovery are verified.
sa_db_drop() {
    local name=${1:-}
    sa_db_validate_name "$name" || return $?
    echo "db: DROP BLOCKED — pre-drop backup, dependency checks, confirmation, and verified rollback are not implemented; no database changes made" >&2
    return 2
}
