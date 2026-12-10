"""fusion2solidcraft convert <bundle> <out.sc> [--connect] [--report <file.json>]

Exit codes: 0 done, 2 bundle refused, 1 any other error.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

from .bundle import BundleRefused, load_bundle
from .convert import convert
from .report import Report
from .session import open_session


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fusion2solidcraft")
    sub = parser.add_subparsers(dest="command", required=True)
    conv = sub.add_parser("convert", help="build a .fusion-bundle in SolidCraft and save it as .sc")
    conv.add_argument("bundle")
    conv.add_argument("out")
    conv.add_argument("--connect", action="store_true", help="use the running SolidCraft app (SOLIDCRAFT_CONNECT)")
    conv.add_argument("--report", help="the JSON report (default: <out>.report.json)")
    conv.add_argument("--cli", default="solidcraft-cli", help="the solidcraft-cli program")
    return parser


def _temp_path(out: str) -> str:
    root, ext = os.path.splitext(out)
    return f"{root}.partial-{os.getpid()}{ext or '.sc'}"


def main(argv: Optional[List[str]] = None) -> int:
    args = _parser().parse_args(sys.argv[1:] if argv is None else argv)
    if not os.path.isfile(args.bundle):
        print(f"There is no bundle file at {args.bundle}.", file=sys.stderr)
        return 1
    try:
        bundle = load_bundle(args.bundle)
    except BundleRefused as refused:
        print(refused.message, file=sys.stderr)
        return 2
    except Exception as err:
        print(f"The bundle {args.bundle} could not be read: {type(err).__name__}: {err}", file=sys.stderr)
        return 1
    out = os.path.abspath(args.out)
    report_path = args.report or out + ".report.json"
    tmp = _temp_path(out)
    report = Report()

    def progress(index: int, total: int, label: str) -> None:
        print(f"[{index + 1}/{total}] {index} {label}", flush=True)

    try:
        session = open_session(connect=args.connect, cli=args.cli, allow_paths=[os.path.dirname(out)])
    except Exception as err:
        print(f"SolidCraft could not start: {err}", file=sys.stderr)
        return 1
    try:
        convert(bundle, session, report, progress)
        session.save(tmp)
        os.replace(tmp, out)
    except Exception as err:
        report.error = str(err)
        print(f"Conversion failed: {err}", file=sys.stderr)
        _remove(tmp)
        _write_report(report, report_path)
        return 1
    except KeyboardInterrupt:
        _remove(tmp)
        raise
    finally:
        session.close()
    if not _write_report(report, report_path):
        return 1
    counts = report.counts()
    final = "not run" if report.final_check is None else "agrees" if report.final_check["ok"] else "differs"
    print(f"Wrote {out}: {counts['converted']} converted, {counts['fallback']} by fallback, {counts['sketch']} sketches, "
          f"efficiency {report.efficiency():.1%}, final compare with export.step: {final}. Report: {report_path}")
    if final == "differs":
        print("The final design differs from export.step: " + "; ".join(report.final_check["reasons"]),
              file=sys.stderr)
    for warning in report.warnings:
        print("Warning: " + warning, file=sys.stderr)
    for note in (report.final_check or {}).get("notes", []):
        print("Note: " + note)
    return 0


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def _write_report(report: Report, path: str) -> bool:
    try:
        report.write(path)
    except OSError as err:
        print(f"The report could not be written to {path}: {err}", file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    sys.exit(main())
