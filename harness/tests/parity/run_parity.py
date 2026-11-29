#!/usr/bin/env python3
"""Run the same hermetic fixture against the Python and C++ StackAlign CLIs.

The runner creates temporary command shims (nginx, ufw, fail2ban-client,
fail2ban-regex, iptables, etc.) from each fixture's checked-in command
snapshots. The Python auditor's known fixed /etc and /var reads are redirected into the fixture rootfs.

Python-only golden capture is intentionally supported while C++ checks are
stubs. Comparison mode is strict: a missing C++ report or any semantic
difference fails the run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PARITY = Path(__file__).resolve().parent
FIXTURES = PARITY / "fixtures"
GOLDENS = PARITY / "expected"

def fixture_system_path(path: str) -> str:
    """Map fixed /etc and /var paths into the active fixture root."""
    root = os.environ.get("STACKALIGN_FIXTURE_ROOTFS")
    if not root or not os.path.isabs(path):
        return path
    normalized = os.path.normpath(path)
    if normalized in ("/etc", "/var") or normalized.startswith(("/etc/", "/var/")):
        return os.path.join(root, normalized.lstrip("/"))
    return path


def fixture_exists(path: str) -> bool:
    return os.path.exists(fixture_system_path(path))

SEVERITIES = {"critical", "high", "medium", "low"}


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_hashes(fixture: Path, manifest: dict[str, Any]) -> None:
    for rel, expected in manifest.get("sha256", {}).items():
        path = (fixture / rel).resolve()
        if fixture.resolve() not in path.parents:
            raise ValueError(f"{fixture.name}: hash path escapes fixture: {rel}")
        if not path.is_file():
            raise ValueError(f"{fixture.name}: hashed input missing: {rel}")
        actual = sha256(path)
        if actual != expected:
            raise ValueError(f"{fixture.name}: SHA-256 mismatch for {rel}: {actual}")


def normalize(report: Any) -> dict[str, Any]:
    if not isinstance(report, dict):
        raise ValueError("report root must be an object")
    verdict = report.get("verdict")
    if verdict not in {"Aligned", "Conditionally Aligned", "Misaligned"}:
        raise ValueError(f"invalid/missing verdict: {verdict!r}")
    raw_findings = report.get("findings")
    raw_gaps = report.get("insufficient_evidence")
    if not isinstance(raw_findings, list) or not isinstance(raw_gaps, list):
        raise ValueError("report must contain findings[] and insufficient_evidence[]")

    findings: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in raw_findings:
        if not isinstance(item, dict):
            raise ValueError("finding entry must be an object")
        layer, key = item.get("layer"), item.get("key")
        severity, kind = item.get("severity"), item.get("type")
        if not all(isinstance(v, str) and v for v in (layer, key, severity, kind)):
            raise ValueError(f"finding lacks layer/key/severity/type: {item!r}")
        if severity.lower() not in SEVERITIES:
            raise ValueError(f"unknown severity {severity!r}")
        identity = (layer, key)
        if identity in seen:
            raise ValueError(f"duplicate finding identity: {identity!r}")
        seen.add(identity)
        findings.append({
            "layer": layer, "key": key,
            "severity": severity.lower(), "type": kind,
        })

    gaps: list[dict[str, str]] = []
    gap_seen: set[tuple[str, str]] = set()
    for item in raw_gaps:
        if not isinstance(item, dict):
            raise ValueError("insufficient_evidence entry must be an object")
        layer, missing = item.get("layer"), item.get("missing")
        if not isinstance(layer, str) or not isinstance(missing, str):
            raise ValueError(f"invalid evidence gap: {item!r}")
        identity = (layer, missing)
        if identity in gap_seen:
            raise ValueError(f"duplicate evidence gap: {identity!r}")
        gap_seen.add(identity)
        gaps.append({"layer": layer, "missing": missing})

    return {
        "verdict": verdict,
        "findings": sorted(findings, key=lambda x: (x["layer"], x["key"])),
        "insufficient_evidence": sorted(gaps, key=lambda x: (x["layer"], x["missing"])),
    }


def command_for(template: list[str], fixture: Path, out: Path) -> list[str]:
    values = {
        "repo": str(ROOT),
        "fixture": str(fixture),
        "out": str(out),
        "python": sys.executable,
    }
    return [part.format(**values) for part in template]


def default_command(kind: str, fixture: Path, out: Path) -> list[str]:
    common = [
        "--out", str(out),
        "--web-root", str(fixture / "web-root"),
        "--ftp-root", str(fixture / "ftp-root"),
    ]
    if kind == "python":
        manifest = load_json(fixture / "case.json")
        profile = manifest.get("profile", "baseline")
        profile_args = ["--profile", profile] if profile != "baseline" else []
        return [
            sys.executable, str(ROOT / "scripts" / "stackalign_audit.py"),
            *common, "--vsftpd-conf", str(fixture / "vsftpd.conf"),
            *profile_args, "--json",
        ]
    return [
        str(ROOT / "build" / "stackalign-harness"),
        *common, "--vsftpd-conf", str(fixture / "vsftpd.conf"),
    ]


def prepare_shims(fixture: Path, out: Path, manifest: dict[str, Any]) -> Path:
    shim_dir = out / "bin"
    shim_dir.mkdir(parents=True, exist_ok=True)
    command_map = manifest.get("commands", {})
    if not isinstance(command_map, dict):
        raise ValueError(f"{fixture.name}: commands must be an object")
    shim_source = """#!/usr/bin/env python3
import json, os, sys
commands = json.loads(os.environ.get("STACKALIGN_FIXTURE_COMMANDS", "{}"))
name = os.path.basename(sys.argv[0])
sys.stdout.write(str(commands.get(name, "")))
"""
    for name in ("nginx", "ufw", "iptables", "ip6tables", "nft",
                 "fail2ban-client", "fail2ban-regex"):
        target = shim_dir / name
        target.write_text(shim_source, encoding="utf-8")
        target.chmod(0o755)
    return shim_dir


def run_backend(kind: str, fixture: Path, out: Path,
                template: list[str] | None, timeout: int,
                manifest: dict[str, Any]) -> tuple[dict[str, Any], int]:
    out.mkdir(parents=True, exist_ok=True)
    shim_dir = prepare_shims(fixture, out, manifest)
    env = os.environ.copy()
    env["STACKALIGN_FIXTURE_MODE"] = "1"
    env["STACKALIGN_FIXTURE_ROOT"] = str(fixture)
    env["STACKALIGN_FIXTURE_ROOTFS"] = str(fixture / "rootfs")
    env["STACKALIGN_FIXTURE_COMMANDS"] = json.dumps(manifest.get("commands", {}))
    env["PATH"] = str(shim_dir) + os.pathsep + env.get("PATH", "")
    command = command_for(template, fixture, out) if template else default_command(kind, fixture, out)
    result = subprocess.run(
        command, cwd=ROOT, env=env, text=True, capture_output=True,
        timeout=timeout, check=False,
    )
    report_path = out / "report.json"
    if not report_path.is_file():
        detail = (result.stdout + "\n" + result.stderr).strip()
        raise RuntimeError(
            f"{kind} produced no {report_path}; exit={result.returncode}; output={detail[-3000:]}"
        )
    report = normalize(load_json(report_path))
    if result.returncode not in (0, 1, 2):
        raise RuntimeError(
            f"{kind} exited {result.returncode}; expected auditor verdict code 0/1/2\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return report, result.returncode


def discover_fixtures(names: list[str]) -> list[Path]:
    if names:
        paths = [FIXTURES / name for name in names]
    else:
        paths = sorted(p for p in FIXTURES.iterdir() if p.is_dir())
    if not names:
        paths = [p for p in paths if (p / "case.json").is_file()]
    if not paths:
        raise ValueError(f"no runnable fixture directories under {FIXTURES}")
    for path in paths:
        if not path.is_dir() or not (path / "case.json").is_file():
            raise ValueError(f"invalid fixture directory: {path}")
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", nargs="*", help="fixture directory names; default: all")
    parser.add_argument("--capture-python-goldens", action="store_true",
                        help="run Python only and write normalized golden reports")
    parser.add_argument("--compare-python-goldens", action="store_true",
                        help="run Python only and compare normalized reports with checked-in goldens")
    parser.add_argument("--python-command", help="JSON array or shell-like argv template")
    parser.add_argument("--cpp-command", help="JSON array or shell-like argv template")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    if args.capture_python_goldens and args.compare_python_goldens:
        parser.error("--capture-python-goldens and --compare-python-goldens are mutually exclusive")
    if not args.capture_python_goldens and not args.compare_python_goldens and not args.cpp_command and not (ROOT / "build" / "stackalign-harness").is_file():
        parser.error("C++ binary missing; build it or use --capture-python-goldens")

    def parse_template(value: str | None) -> list[str] | None:
        if value is None:
            return None
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list) and all(isinstance(x, str) for x in parsed):
                return parsed
        except json.JSONDecodeError:
            pass
        return shlex.split(value)

    py_template = parse_template(args.python_command)
    cpp_template = parse_template(args.cpp_command)
    failures = 0
    for fixture in discover_fixtures(args.fixtures):
        manifest = load_json(fixture / "case.json")
        verify_hashes(fixture, manifest)
        if not args.capture_python_goldens and not args.compare_python_goldens and not manifest.get("cpp_parity", True):
            print(f"SKIP {fixture.name}: Python-only profile; no C++ implementation is claimed")
            continue
        with tempfile.TemporaryDirectory(prefix=f"stackalign-{fixture.name}-") as td:
            base = Path(td)
            py_report, py_code = run_backend(
                "python", fixture, base / "python", py_template, args.timeout, manifest)
            if args.capture_python_goldens:
                golden = GOLDENS / f"{fixture.name}.json"
                golden.parent.mkdir(parents=True, exist_ok=True)
                golden.write_text(json.dumps({
                    "fixture": fixture.name,
                    "python_exit_code": py_code,
                    "normalized": py_report,
                }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                print(f"CAPTURED {fixture.name}: {golden.relative_to(ROOT)}")
                continue
            if args.compare_python_goldens:
                golden = GOLDENS / f"{fixture.name}.json"
                if not golden.is_file():
                    failures += 1
                    print(f"FAIL {fixture.name}: golden missing: {golden.relative_to(ROOT)}")
                    continue
                expected = load_json(golden)
                if expected.get("fixture") != fixture.name or expected.get("python_exit_code") != py_code or expected.get("normalized") != py_report:
                    failures += 1
                    print(f"FAIL {fixture.name}: Python report differs from checked-in golden")
                else:
                    print(f"PASS {fixture.name} (Python vs golden)")
                continue
            cpp_report, cpp_code = run_backend(
                "cpp", fixture, base / "cpp", cpp_template, args.timeout, manifest)
            differences = []
            if py_report != cpp_report:
                for field in ("verdict", "findings", "insufficient_evidence"):
                    if py_report[field] != cpp_report[field]:
                        differences.append(field)
            if py_code != cpp_code:
                differences.append("exit_code")
            if differences:
                failures += 1
                print(f"FAIL {fixture.name}: mismatch in {', '.join(differences)}")
                print("  Python:", json.dumps(py_report, sort_keys=True))
                print("  C++:   ", json.dumps(cpp_report, sort_keys=True))
            else:
                print(f"PASS {fixture.name}")
    if args.capture_python_goldens:
        print("Python goldens captured. This is not Python/C++ parity.")
        return 0
    if args.compare_python_goldens:
        print(f"Python golden comparison: {failures} failed fixture(s). This is not Python/C++ parity.")
        return 1 if failures else 0
    print(f"Parity result: {failures} failed fixture(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"parity runner error: {exc}", file=sys.stderr)
        raise SystemExit(2)
