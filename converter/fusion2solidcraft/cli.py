"""fusion2solidcraft convert <bundle> <out.sc> [--connect] [--report <file.json>]

Exit codes: 0 done, 2 bundle refused, 1 any other error.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from typing import List, Optional

from .bundle import BundleRefused, load_bundle
from .convert import ConversionError, convert
from .mcp_client import McpError
from .report import Report
from .launch import open_session

log = logging.getLogger(__name__)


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


class _Stop(Exception):
    """Ends the run with an exit code. The message for the user is printed already."""

    def __init__(self, code: int):
        super().__init__(code)
        self.code = code


def main(argv: Optional[List[str]] = None) -> int:
    args = _parser().parse_args(sys.argv[1:] if argv is None else argv)
    out = os.path.abspath(args.out)
    report_path = args.report or out + ".report.json"
    report = Report()
    try:
        bundle = _load(args.bundle)
        session = _start(args, out)
        _convert_and_save(bundle, session, report, out, report_path)
    except _Stop as stop:
        return stop.code
    if not _write_report(report, report_path):
        return 1
    _print_summary(report, out, report_path)
    return 0


def _load(path: str):
    if not os.path.isfile(path):
        print(f"There is no bundle file at {path}.", file=sys.stderr)
        raise _Stop(1)
    try:
        return load_bundle(path)
    except BundleRefused as refused:
        print(refused.message, file=sys.stderr)
        raise _Stop(2) from refused
    except Exception as err:
        # load_bundle turns every expected problem into BundleRefused, so this is a defect: keep its traceback.
        log.exception("Unexpected error while reading the bundle %s", path)
        print(f"The bundle {path} could not be read: {type(err).__name__}: {err}", file=sys.stderr)
        raise _Stop(1) from err


def _start(args: argparse.Namespace, out: str):
    try:
        return open_session(connect=args.connect, cli=args.cli, allow_paths=[os.path.dirname(out)])
    except (McpError, OSError) as err:
        print(f"SolidCraft could not start: {err}", file=sys.stderr)
        raise _Stop(1) from err


def _progress(index: int, total: int, label: str) -> None:
    print(f"[{index + 1}/{total}] {index} {label}", flush=True)


def _convert_and_save(bundle, session, report: Report, out: str, report_path: str) -> None:
    """Build the design, save it to a temp file and rename that to `out`. On an error the report holds the error and
    no file is left at `out`."""
    tmp = _temp_path(out)
    try:
        convert(bundle, session, report, _progress)
        session.save(tmp)
        os.replace(tmp, out)
    except (ConversionError, McpError, OSError) as err:
        _fail(report, report_path, tmp, err)
    except Exception as err:  # pylint: disable=broad-exception-caught
        log.exception("Unexpected error in the conversion")
        _fail(report, report_path, tmp, err)
    except KeyboardInterrupt:
        _remove(tmp)
        raise
    finally:
        session.close()


def _fail(report: Report, report_path: str, tmp: str, err: Exception) -> None:
    report.error = str(err)
    print(f"Conversion failed: {err}", file=sys.stderr)
    _remove(tmp)
    _write_report(report, report_path)
    raise _Stop(1) from err


def _suppressed_note(counts: dict) -> str:
    return f"{counts['suppressed']} suppressed, " if counts["suppressed"] else ""


def _print_summary(report: Report, out: str, report_path: str) -> None:
    counts = report.counts()
    final = "not run" if report.final_check is None else "agrees" if report.final_check["ok"] else "differs"
    print(f"Wrote {out}: {counts['converted']} converted, {counts['fallback']} by fallback, {counts['sketch']} sketches, "
          f"{_suppressed_note(counts)}efficiency {report.efficiency():.1%}, final compare with export.step: {final}. "
          f"Report: {report_path}")
    if final == "differs":
        print("The final design differs from export.step: " + "; ".join(report.final_check["reasons"]),
              file=sys.stderr)
    for warning in report.warnings:
        print("Warning: " + warning, file=sys.stderr)
    for note in (report.final_check or {}).get("notes", []):
        print("Note: " + note)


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
