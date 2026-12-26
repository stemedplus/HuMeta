# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Command line access to HuMeta record validation and metadata export.

Examples:
    python -m oem validate record.json
    python -m oem validate oem/examples/ice-cream-project.json
    python -m oem export oem/examples/ice-cream-project.json --format datacite-json
    python -m oem export record.json --format datacite-xml --output record.xml
    python -m oem export record.json --format ddi --output record.ddi.xml

A record JSON file and a HuMeta project file are both accepted. A project
file holds the study record beside the answers and sources gathered in the
app, and the study record is the part that is validated and exported.

Validation errors make the command exit with status 1. Files that cannot be
read or parsed, and output files that cannot be written, exit with status 2.
Warnings are reported but do not make validation fail.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from oem import ddi, profile
from oem.vocab import LEGACY_PROJECT_FILE_FORMATS, PROJECT_FILE_FORMAT

EXPORT_FORMATS = ("datacite-json", "datacite-xml", "ddi")
PROJECT_FILE_FORMATS = (PROJECT_FILE_FORMAT, *LEGACY_PROJECT_FILE_FORMATS)


class CliError(Exception):
    """An input or output problem that should be reported without a traceback."""


def _record_from_project(data: dict, path: Path) -> dict:
    if data.get("format") not in PROJECT_FILE_FORMATS:
        raise CliError(
            f"cannot read {path}: not a HuMeta project file "
            f"(expected format {PROJECT_FILE_FORMAT!r})"
        )
    study = data.get("profile_record")
    if not isinstance(study, dict):
        raise CliError(f"cannot read {path}: the project file has no study record")
    return study


def _load_record(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CliError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CliError(
            f"cannot parse {path} as JSON: {exc.msg} "
            f"at line {exc.lineno}, column {exc.colno}"
        ) from exc
    if not isinstance(data, dict):
        return None
    if path.suffix.lower() == ".humeta" or data.get("format") in PROJECT_FILE_FORMATS:
        return _record_from_project(data, path)
    if "profile" not in data:
        return None
    return data


def _format_issue(issue: profile.Issue) -> str:
    rule = f" [{issue.rule}]" if issue.rule else ""
    return f"{issue.severity}: {issue.element}: {issue.message}{rule}"


def _validate(record: dict) -> tuple[list[profile.Issue], list[profile.Issue]]:
    issues = profile.validate(record)
    errors = [issue for issue in issues if issue.severity == "error"]
    warnings = [issue for issue in issues if issue.severity != "error"]
    return errors, warnings


def _run_validate(path: Path) -> int:
    record = _load_record(path)
    if record is None:
        print(f"error: {path} doesn't look like a HuMeta record or project file.")
        return 1
    errors, warnings = _validate(record)
    for issue in [*errors, *warnings]:
        print(_format_issue(issue))
    if errors:
        print(f"{path}: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"{path}: valid ({len(warnings)} warning(s))")
    return 0


def _export_text(record: dict, export_format: str) -> str:
    if export_format == "datacite-json":
        return json.dumps(profile.to_datacite_json(record), indent=2) + "\n"
    if export_format == "datacite-xml":
        return profile.to_datacite_xml(record)
    return ddi.to_ddi_codebook_xml(record)


def _run_export(path: Path, export_format: str, output: Path | None) -> int:
    record = _load_record(path)
    if record is None:
        print(
            f"error: {path} doesn't look like a HuMeta record or project file.",
            file=sys.stderr,
        )
        return 1
    errors, warnings = _validate(record)
    for issue in [*errors, *warnings]:
        print(_format_issue(issue), file=sys.stderr)
    if errors:
        print(
            f"{path}: not exported ({len(errors)} error(s), "
            f"{len(warnings)} warning(s))",
            file=sys.stderr,
        )
        return 1
    try:
        text = _export_text(record, export_format)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if output is None:
        sys.stdout.write(text)
        return 0
    try:
        output.write_text(text, encoding="utf-8")
    except OSError as exc:
        raise CliError(f"cannot write {output}: {exc.strerror or exc}") from exc
    print(f"{path}: exported {export_format} to {output}", file=sys.stderr)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m oem",
        description="Validate a HuMeta record or export it as metadata.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser(
        "validate", help="check a record against the HuMeta profile"
    )
    validate_parser.add_argument(
        "path",
        type=Path,
        help="path to a HuMeta record JSON file or a .humeta project file",
    )

    export_parser = subparsers.add_parser(
        "export", help="export a valid record as DataCite or DDI metadata"
    )
    export_parser.add_argument(
        "path",
        type=Path,
        help="path to a HuMeta record JSON file or a .humeta project file",
    )
    export_parser.add_argument(
        "--format",
        choices=EXPORT_FORMATS,
        default="datacite-json",
        help="metadata format to write (default: datacite-json)",
    )
    export_parser.add_argument(
        "--output",
        type=Path,
        help="write the export to this file instead of standard output",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "validate":
            return _run_validate(args.path)
        return _run_export(args.path, args.format, args.output)
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
