# Configuration schema

## Runtime schema (version 1)

The runtime parser accepts only the following keys. Unknown sections and keys are rejected.

    [meta]
    config_version=1
    allow_override=0

    [security]
    password_mode=machine
    passphrase_wordlist=/absolute/canonical/path/to/wordlist

- `meta.config_version` is required and must equal `1`.
- `meta.allow_override` is optional and accepts only `0` or `1`.
- `security.password_mode` is optional and accepts `machine`, `human-passphrase`, or `human-legacy`.
- `security.passphrase_wordlist` is optional and must name an existing, regular, non-symlink file by its canonical absolute path.
- Configuration is parsed as data; values are never sourced or evaluated.
- Duplicate keys are rejected unless `meta.allow_override=1`, in which case the last value wins with a warning.

The server, PHP, Redis, and site examples below remain design proposals only. They are not accepted runtime keys and will be rejected until their validation, isolation, and lifecycle contracts are implemented.

## Proposed future configuration (not accepted by runtime parser)

## Server role

    [server]
    role=master_lemp
    tenant_mode=pool
    sites_dir=/srv/sites

Supported role values proposed here are master_lemp and slave_web. A slave_web node is web-only and normally has no local MariaDB. Local service costs are role/configuration inputs to the common tuner, not hardcoded role-specific formulas.

## PHP workload

    [php]
    workload=plain

Proposed workload values: plain, wordpress, laravel, xcart. Workload policy floors are advisory. The only hard sizing refusal is arithmetic infeasibility.

## Redis services

    [redis.sessions]
    enabled=false
    maxmemory_mib=32
    maxmemory_policy=noeviction
    port=6379

    [redis.cache]
    enabled=false
    maxmemory_mib=64
    maxmemory_policy=allkeys-lru
    port=6380

X-Cart's guarded workload defaults may enable both instances. These values are configured service costs, not optimization variables. Explicit user values override workload defaults. Disabled or externally hosted Redis has no local memory reservation.

## Slave-web tenants

    [site.<slug>]
    domain=example.test
    user=site_<slug>
    pool=site_<slug>
    isolation=pool
    memory_max_mib=256
    cpu_quota_pct=100
    egress=loopback_db_only
    open_basedir_extra=
    php_version=8.3

The proposed server-level tenant_mode values are pool and free_for_all. pool means a distinct Unix user, PHP-FPM pool/socket, and private state directories per site. It does not, by itself, provide per-site cgroups or a kernel security boundary. free_for_all shares identity/pool/temp state and is single-tenant only; shared www-data is never multi-tenant isolation.

The exact accepted keys, defaults, types, path validation, and compatibility rules must be finalized with parser implementation and tests. See [ISOLATION.md](ISOLATION.md).

## Atomic persistence primitive

**Implemented primitive; not yet wired to a CLI or a finalized product schema.**

`sa_config_write_atomic <absolute-path>` in `lib/config.sh` reads bytes from
stdin and stages them in the destination directory before an atomic rename.
It is deliberately schema-agnostic: callers must validate the complete
configuration before calling it.

- Parent directory must already exist; it is resolved physically and is not
  created implicitly.
- Final-component symlinks and non-regular existing targets are refused.
- A per-target `mkdir` lock serializes cooperating writers. Existing locks,
  including stale locks left by SIGKILL, cause a fail-closed refusal; stale
  lock removal requires operator inspection.
- Existing file ownership and mode are preserved. New files are mode 0600.
- Failed staging or validation-by-caller must leave the previous target intact.
- Temporary files are created beside the target so rename remains on one
  filesystem.
- The primitive guarantees atomic visibility on supported Linux filesystems,
  not fsync/power-loss durability or protection from non-cooperating writers
  that bypass the lock.

This primitive does not decide the accepted schema, defaults, precedence,
secret separation, or migration policy. Those remain design decisions and
must be finalized before the writer is connected to a user-facing config
update command.


## Runtime validation command and file trust boundary

The accepted runtime schema remains intentionally narrow: `meta.config_version`, `meta.allow_override`, `security.password_mode`, and `security.passphrase_wordlist`. The parser rejects unknown sections and keys and validates the supported value types/enumerations. The broader server/PHP/Redis/site examples above are proposals, not accepted runtime configuration.

`stackalign config validate [file]` is a read-only validation command. It does not write configuration, migrate versions, apply settings, create identities/pools, or prove host compatibility. When omitted, the file defaults to `/etc/stackalign/stackalign.conf`; an explicit path must be absolute, canonical, regular, non-symlinked, and owned by the effective user (or root-owned when read by a non-root inspector). Its immediate parent directory must follow the same owner rule. Neither file nor parent may be group/world writable. A root process accepts only root-owned input. The loader never sources or evaluates configuration bytes.

The atomic writer is a separate schema-agnostic primitive. Its parent directory and existing target must be owned by the effective user and not group/world writable; symlinked/non-canonical parent paths are refused. New files are mode 0600. It uses same-directory staging, a cooperating-writer lock, and atomic rename. It does not claim fsync/power-loss durability, nor protection from a non-cooperating writer racing after the final identity check. A stale lock requires operator inspection.
