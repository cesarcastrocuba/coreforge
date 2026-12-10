"""``coreforge``: the shared helpers as commands, for release and CI workflows.

Forges keep their own CLIs (argparse in HandbookForge, Typer in DocForge) and import the
modules; these commands exist so that workflows in any repository can run the same checks
without a forge installed.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .buildinfo import BuildInfo, collect_artifacts, lock_entry, verify_checksums, write_build_info
from .ci import report
from .pins import check_pins, find_pins
from .release import release_check
from .result import EXIT_ERROR, Result, exit_code, render_text


def _emit(result: Result, as_json: bool) -> int:
    sys.stdout.write(result.to_json() if as_json else render_text(result))
    return exit_code(result)


def _release_check(args: argparse.Namespace) -> int:
    result = release_check(
        args.version,
        root=Path(args.root),
        changelog=args.changelog,
        version_files=args.version_file,
        existing_tags=args.existing_tag,
        product=args.product,
        tag_prefix=args.tag_prefix,
    )
    if args.notes and result.ok:
        Path(args.notes).write_text(result.data["notes"], encoding="utf-8")
        result.artifacts.append(args.notes)
    return _emit(result, args.json)


def _build_info(args: argparse.Namespace) -> int:
    root = Path(args.dir)
    info = BuildInfo(
        product=args.product,
        version=args.version,
        commit=args.commit,
        source_date_epoch=args.epoch,
        tools=dict(item.split("=", 1) for item in args.tool),
        lock=lock_entry(Path(args.lock_root), Path(args.lock)) if args.lock else None,
        artifacts=collect_artifacts(root),
    )
    written = write_build_info(root, info, checksums=not args.no_checksums)
    result = Result(command="build-info", product=args.product, artifacts=[str(p) for p in written])
    result.data["artifacts"] = len(info.artifacts)
    return _emit(result, args.json)


def _verify(args: argparse.Namespace) -> int:
    return _emit(verify_checksums(Path(args.dir), args.product), args.json)


def _pins(args: argparse.Namespace) -> int:
    pins = []
    for name in args.files:
        path = Path(name)
        pins.extend(find_pins(name, path.read_text(encoding="utf-8"), args.repo or None))
    return _emit(check_pins(pins, args.product), args.json)


def _ci_report(args: argparse.Namespace) -> int:
    results = [Result.from_dict(json.loads(Path(p).read_text(encoding="utf-8"))) for p in args.results]
    ok = report(results, stream=sys.stdout, limit=args.limit)
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="coreforge", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"coreforge {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--json", action="store_true", help="print one coreforge.result/v1 document")
        p.add_argument("--product", default="coreforge", help="product named in the result")

    p = sub.add_parser("release-check", help="check version files, changelog and tag before a release")
    p.add_argument("version")
    p.add_argument("--root", default=".")
    p.add_argument("--changelog", default="CHANGELOG.md")
    p.add_argument("--version-file", action="append", default=[], help="file that must declare the version")
    p.add_argument("--existing-tag", action="append", default=[], help="a tag that already exists")
    p.add_argument("--tag-prefix", default="v")
    p.add_argument("--notes", help="write the changelog section here when the check passes")
    common(p)
    p.set_defaults(func=_release_check)

    p = sub.add_parser("build-info", help="write build-info.json and SHA256SUMS for a directory")
    p.add_argument("dir")
    p.add_argument("--version", required=True)
    p.add_argument("--commit")
    p.add_argument("--epoch", type=int)
    p.add_argument("--tool", action="append", default=[], metavar="NAME=VERSION")
    p.add_argument("--lock", help="the lock or pin file the build used")
    p.add_argument("--lock-root", default=".")
    p.add_argument("--no-checksums", action="store_true")
    common(p)
    p.set_defaults(func=_build_info)

    p = sub.add_parser("verify-checksums", help="check the files listed in DIR/SHA256SUMS")
    p.add_argument("dir")
    common(p)
    p.set_defaults(func=_verify)

    p = sub.add_parser("check-pins", help="report Git pins that are not an exact commit")
    p.add_argument("files", nargs="+")
    p.add_argument("--repo", action="append", default=[], help="only pins of owner/name")
    common(p)
    p.set_defaults(func=_pins)

    p = sub.add_parser("ci-report", help="annotations and a job summary from result JSON files")
    p.add_argument("results", nargs="+")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=_ci_report)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (OSError, ValueError, KeyError) as exc:
        sys.stderr.write(f"coreforge {args.command}: {exc}\n")
        return EXIT_ERROR
