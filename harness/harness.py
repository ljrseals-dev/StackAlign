#!/usr/bin/env python3
"""StackAlign Harness — wrapper and finding-level baseline regression gate.

This file is an additive companion to scripts/stackalign_audit.py. It leaves the
existing auditor, its report schema, and the repository's files unchanged.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "unknown": 4}
VERDICT_RANK = {"Aligned": 0, "Conditionally Aligned": 1, "Misaligned": 2}
AUDIT_EXIT_CODES = {0, 1, 2}


def read_report(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read report {path}: {exc}") from exc
    if (not isinstance(data, dict)
            or not isinstance(data.get("findings"), list)
            or data.get("verdict") not in VERDICT_RANK):
        raise ValueError(
            f"invalid report shape at {path}: expected verdict and findings[]")
    return data


def finding_key(finding: dict[str, Any]) -> tuple[str, str]:
    return (str(finding.get("layer", "")), str(finding.get("key", "")))


def severity_rank(value: Any) -> int:
    return SEVERITY_RANK.get(str(value).lower(), SEVERITY_RANK["unknown"])


def comparable_findings(report: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    """Index findings by (layer, key); exclude evidence-gap placeholders."""
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    for item in report.get("findings", []):
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type", "")).lower()
        if kind == "insufficient_evidence" or "insufficient_evidence" in str(item.get("key", "")).lower():
            continue
        indexed[finding_key(item)] = item
    return indexed


def compare_reports(current: dict[str, Any], baseline: dict[str, Any]) -> list[dict[str, Any]]:
    base = comparable_findings(baseline)
    now = comparable_findings(current)
    regressions: list[dict[str, Any]] = []
    if VERDICT_RANK[current["verdict"]] > VERDICT_RANK[baseline["verdict"]]:
        regressions.append({
            "kind": "verdict_regression",
            "baseline_verdict": baseline["verdict"],
            "current_verdict": current["verdict"],
            "detail": "overall StackAlign verdict worsened",
        })

    for identity, finding in sorted(now.items()):
        previous = base.get(identity)
        layer, key = identity
        severity = str(finding.get("severity", "unknown")).lower()
        if previous is None:
            regressions.append({
                "kind": "new_finding",
                "layer": layer,
                "key": key,
                "severity": severity,
                "detail": str(finding.get("detail", "")),
            })
            continue
        old_severity = str(previous.get("severity", "unknown")).lower()
        if severity_rank(severity) < severity_rank(old_severity):
            regressions.append({
                "kind": "severity_increase",
                "layer": layer,
                "key": key,
                "baseline_severity": old_severity,
                "current_severity": severity,
                "detail": str(finding.get("detail", "")),
            })

    return regressions


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run StackAlign's read-only auditor and optionally compare findings to a baseline."
    )
    parser.add_argument("--audit-script", default="scripts/stackalign_audit.py",
                       help="Existing auditor script (left unchanged).")
    parser.add_argument("--out", default="stackalign-evidence",
                       help="Evidence output directory passed through to the auditor.")
    parser.add_argument("--assert-baseline", metavar="REPORT_JSON",
                       help="Reviewed baseline report; exit 3 on finding regression.")
    parser.add_argument("--regression-out", metavar="PATH",
                       help="Regression JSON path (default: OUT/regression.json).")
    parser.add_argument("--web-root", default="/var/www/ljrseals-dev")
    parser.add_argument("--ftp-root", default="/srv/ljrseals-dev-ftp")
    parser.add_argument("--vsftpd-conf", default="/etc/vsftpd.conf")
    parser.add_argument("--json", action="store_true",
                       help="Print the auditor report JSON after execution.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    audit_script = Path(args.audit_script)
    outdir = Path(args.out)
    if not audit_script.is_file():
        print(f"ERROR: auditor script not found: {audit_script}", file=sys.stderr)
        return 2

    command = [
        sys.executable, str(audit_script),
        "--web-root", args.web_root,
        "--ftp-root", args.ftp_root,
        "--vsftpd-conf", args.vsftpd_conf,
        "--out", str(outdir),
    ]
    if args.json:
        command.append("--json")

    print("Running existing StackAlign auditor (read-only)...", flush=True)
    run = subprocess.run(command, text=True, capture_output=True)
    if run.stdout:
        print(run.stdout, end="" if run.stdout.endswith("\n") else "\n")
    if run.stderr:
        print(run.stderr, file=sys.stderr, end="" if run.stderr.endswith("\n") else "\n")
    if run.returncode not in AUDIT_EXIT_CODES:
        print(f"ERROR: auditor exited with unexpected code {run.returncode}; baseline comparison skipped.",
              file=sys.stderr)
        return run.returncode

    report_path = outdir / "report.json"
    try:
        current = read_report(report_path)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not args.assert_baseline:
        print("Baseline comparison: NOT RUN (no --assert-baseline supplied).")
        return run.returncode

    baseline_path = Path(args.assert_baseline)
    try:
        baseline = read_report(baseline_path)
    except ValueError as exc:
        print(f"BASELINE ERROR: {exc}", file=sys.stderr)
        return 3

    regressions = compare_reports(current, baseline)
    regression_path = Path(args.regression_out) if args.regression_out else outdir / "regression.json"
    write_json(regression_path, {
        "baseline": str(baseline_path),
        "current_report": str(report_path),
        "regression_count": len(regressions),
        "regressions": regressions,
    })

    print(f"Baseline comparison: {len(regressions)} regression(s)")
    print(f"Regression details: {regression_path}")
    for item in regressions:
        if item["kind"] == "new_finding":
            print(f"  NEW [{item['severity']}] {item['layer']} :: {item['key']}")
        elif item["kind"] == "severity_increase":
            print(f"  SEVERITY INCREASE [{item['baseline_severity']} -> "
                  f"{item['current_severity']}] {item['layer']} :: {item['key']}")
        else:
            print(f"  VERDICT REGRESSION [{item['baseline_verdict']} -> "
                  f"{item['current_verdict']}]")

    return 3 if regressions else run.returncode


if __name__ == "__main__":
    sys.exit(main())
