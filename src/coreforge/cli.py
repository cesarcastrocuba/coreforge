"""``coreforge``: the shared helpers as commands, for release and CI workflows.

Forges keep their own CLIs (argparse in HandbookForge, Typer in DocForge) and import the
modules; these commands exist so that workflows in any repository can run the same checks
without a forge installed.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import __version__
from .buildinfo import BuildInfo, collect_artifacts, lock_entry, verify_checksums, write_build_info
from .ci import report
from .conventions import check_branch, check_commit_message, check_header, check_tag, load_conventions
from .currency import doc_currency
from .licenses import check_licenses
from .pins import check_pins, find_pins
from .prcomment import upsert_comment
from .release import release_check
from .repos import Registry, check_catalog, check_registry, load_registry, packaged_registry, parse_registry
from .reproducible import source_date_epoch
from .result import EXIT_ERROR, Result, Severity, exit_code, render_text
from .sitecheck import SiteCheckError, check_built_site, check_site
from .stack import audit_markdown, audit_stack, check_stack, latest_release, write_stack_docs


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


def _conventions(args: argparse.Namespace) -> int:
    conventions = load_conventions(Path(args.root)).with_types(args.extra_type)
    result = Result(command="conventions", product=args.product)
    for name in args.branch:
        check_branch(name, conventions, result)
    for title in args.title:
        check_header(title, conventions, result)
    for path in args.commit_msg:
        check_commit_message(Path(path).read_text(encoding="utf-8"), conventions, result, where=path)
    for tag in args.tag:
        check_tag(tag, conventions, result)
    return _emit(result, args.json)


def _licenses(args: argparse.Namespace) -> int:
    exceptions = dict(item.split("=", 1) for item in args.allow)
    return _emit(check_licenses(exceptions=exceptions, strict=args.strict, product=args.product), args.json)


def _pr_comment(args: argparse.Namespace) -> int:
    body = Path(args.body_file).read_text(encoding="utf-8")
    action, comment_id = upsert_comment(args.repo, args.pr, args.key, body)
    sys.stdout.write(f"{action} comment {comment_id}\n")
    return 0


def _epoch(args: argparse.Namespace) -> int:
    sys.stdout.write(f"{source_date_epoch(Path(args.repo), args.commit)}\n")
    return 0


def _site_check(args: argparse.Namespace) -> int:
    try:
        if (args.url is None) == (args.dir is None):
            raise SiteCheckError("give either the URL of the deployed site or --dir with the built folder")
        if args.dir is not None:
            result = check_built_site(
                args.dir, ["", *args.page], base_path=args.base, timeout=args.timeout, product=args.product
            )
            return _emit(result, args.json)
        result = check_site(
            args.url,
            ["", *args.page],
            attempts=args.attempts,
            wait=args.wait,
            timeout=args.timeout,
            product=args.product,
        )
    except SiteCheckError as exc:
        sys.stderr.write(f"coreforge site-check: {exc}\n")
        return EXIT_ERROR
    return _emit(result, args.json)


def _repos(args: argparse.Namespace) -> int:
    path = Path(args.file)
    data = json.loads(path.read_text(encoding="utf-8"))
    result = check_registry(data, file=str(path))
    registry = parse_registry(data)
    if args.catalog and result.ok:
        catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
        result.problems.extend(check_catalog(registry, catalog.get("books", []), file=args.catalog).problems)
    if not result.ok or args.json:
        return _emit(result, args.json)
    repos = [repo for repo in registry.repos if args.kind is None or repo.kind == args.kind]
    if args.active:
        repos = [repo for repo in repos if repo.active]
    if args.checks:
        sys.stdout.writelines(f"{check}\n" for check in registry.required_checks(args.checks))
    elif args.sites:
        sys.stdout.writelines(f"{repo.name}\t{repo.title}\t{repo.site}\n" for repo in repos if repo.site)
    elif args.codeql:
        sys.stdout.writelines(f"{repo.name}\n" for repo in repos if registry.codeql(repo.name))
    else:
        sys.stdout.writelines(f"{repo.name}\n" for repo in repos)
    return 0


def _registry(path: str | None) -> Registry:
    """The registry at ``path``; without one, ``sdlc/repos.json`` if present, else the packaged copy."""

    if path:
        return load_registry(Path(path))
    local = Path("sdlc/repos.json")
    return load_registry(local) if local.is_file() else packaged_registry()


def _arch_check(args: argparse.Namespace) -> int:
    from .arch import check_architecture

    result = check_architecture(Path(args.root), _registry(args.registry), args.repo, paths=args.path or None)
    if args.github:
        from .result import github_annotations

        sys.stdout.write(github_annotations(result))
    return _emit(result, args.json)


def _coverage(args: argparse.Namespace) -> int:
    from .coverage import check_coverage

    floor = args.floor
    if floor is None:
        registry = _registry(args.registry)
        floor = registry.get(args.repo).coverage_floor if args.repo in registry.names() else None
    return _emit(check_coverage(Path(args.report), product=args.repo, floor=floor), args.json)


def _scorecard(args: argparse.Namespace) -> int:
    from .scorecard import check_scorecard, summary_table

    result = check_scorecard([Path(report) for report in args.report], minimum=args.minimum)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write(summary_table(result))
    return _emit(result, args.json)


def _testing(args: argparse.Namespace) -> int:
    registry = _registry(args.registry)
    rows: list[dict[str, Any]] = [
        {
            "repo": repo.name,
            "kind": repo.kind,
            "layer": repo.layer,
            "coverage_floor": repo.coverage_floor,
            "tests": registry.tests(repo.name),
        }
        for repo in registry.repos
        if (args.repo is None or repo.name == args.repo) and repo.active
    ]
    if args.json:
        types = registry.testing.get("types", {})
        sys.stdout.write(json.dumps({"types": types, "layers": registry.layer_titles, "repos": rows}, indent=2) + "\n")
        return 0
    for row in rows:
        required = sorted(test for test, level in row["tests"].items() if level == "required")
        floor = "-" if row["coverage_floor"] is None else f"{row['coverage_floor']} %"
        sys.stdout.write(f"{row['repo']}\t{row['layer'] or '-'}\t{floor}\t{', '.join(required)}\n")
    return 0


def _stack_check(args: argparse.Namespace) -> int:
    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    result = check_stack(Path(args.root), registry, repo=args.repo, exact=args.exact)
    if args.github:
        from .result import github_annotations

        sys.stdout.write(github_annotations(result))
    return _emit(result, args.json)


def _doc_currency(args: argparse.Namespace) -> int:
    return _emit(doc_currency(Path(args.root), Path(args.config), product=args.product), args.json)


def _evidence(args: argparse.Namespace) -> int:
    from . import evidence

    result = Result(command=f"evidence {args.action}", product=args.product)
    try:
        if args.action == "capture":
            with evidence.serve(Path(args.site)) as base:
                files = evidence.capture(base, args.page or ["index.html"], Path(args.out), full_page=args.full_page)
            result.artifacts.extend(str(path) for path in files)
        elif args.action == "compare":
            report = evidence.compare(Path(args.before), Path(args.after), Path(args.out))
            result.data["compare"] = report
            for name, row in report.items():
                if row["ratio"] > args.threshold:
                    result.add("evidence-changed", f"{name}: {row['ratio']:.2%} of pixels changed", Severity.WARNING)
        else:
            files = evidence.pdf_to_png(Path(args.pdf), Path(args.out), dpi=args.dpi)
            result.artifacts.extend(str(path) for path in files)
    except evidence.EvidenceError as exc:
        result.add("evidence-unavailable", str(exc))
    return _emit(result, args.json)


def _stack_docs(args: argparse.Namespace) -> int:
    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    if args.write:
        changed = write_stack_docs(Path(args.root), registry, repo=args.repo)
        print(f"CONTRIBUTING.md {'updated' if changed else 'already current'}")
        return 0
    result = check_stack(Path(args.root), registry, repo=args.repo, docs=True)
    result.problems = [item for item in result.problems if item.code.startswith("stack-docs")]
    result.command = "stack-docs"
    return _emit(result, args.json)


def _repin(args: argparse.Namespace) -> int:
    from coreforge.stack import repin_stack

    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    root = Path(args.root)
    changes = repin_stack(root, registry, repo=args.repo)
    result = Result(command="repin", product="coreforge")
    for change in changes:
        print(f"{change['file']}:{change['line']}: {change['name']} {change['old']} -> {change['new']}")
    contributing = root / "CONTRIBUTING.md"
    if changes and contributing.is_file() and "coreforge:stack:begin" in contributing.read_text(encoding="utf-8"):
        write_stack_docs(root, registry, repo=args.repo)
    result.data["changes"] = changes
    if not changes:
        print("every pin already matches the registry")
    return _emit(result, args.json) if args.json else 0


def _stack_audit(args: argparse.Namespace) -> int:
    import subprocess
    import tempfile

    raw = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    registry = parse_registry(raw)
    names = args.repo or [repo.name for repo in registry.repos if repo.active]
    base = args.base.rstrip("/")
    with tempfile.TemporaryDirectory() as tmp:
        checkouts = {}
        for name in names:
            target = Path(tmp) / name
            subprocess.run(
                ["git", "clone", "--quiet", "--depth", "1", f"{base}/{registry.owner}/{name}.git", str(target)],
                check=True,
            )
            checkouts[name] = target
        latest = {}
        if not args.no_tags:
            for forge in raw.get("stack", {}).get("forges", {}):
                latest[forge] = latest_release(f"{base}/{registry.owner}/{forge}.git")
        result = audit_stack(raw, checkouts, latest=latest)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write("## Technical stack audit\n\n" + audit_markdown(result))
    if args.github:
        from .result import github_annotations

        sys.stdout.write(github_annotations(result))
    return _emit(result, args.json)


def _stack_sync(args: argparse.Namespace) -> int:
    import os
    import subprocess
    import tempfile

    from . import stacksync
    from .prcomment import API, _http

    raw = _registry_json(args.registry)
    registry = parse_registry(raw)
    token = os.environ.get("STACK_SYNC_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if args.push and not token:
        print("stack-sync --push needs STACK_SYNC_TOKEN or GITHUB_TOKEN", file=sys.stderr)
        return 2
    http = _http(token)
    base = args.base.rstrip("/")
    host = base.split("://", 1)[-1]
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    run_url = (
        f"{server}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        if os.environ.get("GITHUB_RUN_ID") and os.environ.get("GITHUB_REPOSITORY")
        else ""
    )
    result = Result(command="stack-sync", product=args.product)
    rows: list[tuple[str, str, str]] = []

    def git(*command: str, cwd: Path) -> None:
        subprocess.run(["git", *command], cwd=cwd, check=True, capture_output=True)

    def clone(name: str, target: Path) -> None:
        url = (
            f"https://x-access-token:{token}@{host}/{registry.owner}/{name}.git"
            if token
            else f"{base}/{registry.owner}/{name}.git"
        )
        subprocess.run(["git", "clone", "--quiet", "--depth", "1", url, str(target)], check=True, capture_output=True)
        git("config", "user.name", "github-actions[bot]", cwd=target)
        git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com", cwd=target)

    def publish(name: str, checkout: Path, branch: str, title: str, body: str) -> str:
        git("checkout", "-B", branch, cwd=checkout)
        git("commit", "--quiet", "--all", "-m", title, cwd=checkout)
        git("push", "--quiet", "--force", "origin", branch, cwd=checkout)
        action, number = stacksync.open_pull_request(
            http, f"{registry.owner}/{name}", branch=branch, title=title, body=body, api=API
        )
        if args.automerge:
            pull = http("GET", f"{API}/repos/{registry.owner}/{name}/pulls/{number}", None)
            try:
                stacksync.enable_auto_merge(http, pull["node_id"], api=API)
            except Exception as exc:  # the repository may not allow auto-merge; the PR stays open
                result.add("stack-sync-automerge", f"{name}#{number}: auto-merge not enabled ({exc})", Severity.WARNING)
        return f"{action} #{number}"

    with tempfile.TemporaryDirectory() as tmp:
        if args.bump_registry:
            bumped = json.loads(json.dumps(raw))
            bumps = stacksync.bump_registry(bumped, stacksync.latest_forges(raw, base))
            for line in bumps:
                print(f"registry: {line}")
            outcome = "current"
            if bumps and args.push:
                checkout = Path(tmp) / "_registry"
                clone(args.self_repo, checkout)
                own = stacksync.write_registry(checkout, bumped, args.self_repo)
                body = "The newest forge releases, from their tags:\n\n" + "".join(f"- {c}\n" for c in bumps)
                if own:
                    body += "\nCoreForge's own pins and generated blocks follow them:\n\n"
                    body += "".join(f"- `{c['file']}`: {c['name']} {c['old']} -> {c['new']}\n" for c in own)
                body += "\nWritten by `coreforge stack-sync --bump-registry` (`CF-DEC-016`)."
                body += f"\n\nRun: {run_url}\n" if run_url else "\n"
                outcome = publish(args.self_repo, checkout, stacksync.REGISTRY_BRANCH, stacksync.REGISTRY_TITLE, body)
            elif bumps:
                outcome = "behind (dry run)"
            rows.append(("registry", "; ".join(bumps) or "-", outcome))
        names = args.repo or [repo.name for repo in registry.repos if repo.active]
        for name in names:
            checkout = Path(tmp) / name
            try:
                clone(name, checkout)
                changes = stacksync.sync_checkout(checkout, raw, name)
                if not changes:
                    rows.append((name, "-", "aligned"))
                    continue
                moved = ", ".join(sorted({f"{c['name']} {c['new']}" for c in changes}))
                for change in changes:
                    print(
                        f"{name}: {change['file']}:{change['line']}: {change['name']} {change['old']} -> {change['new']}"
                    )
                if args.push:
                    body = stacksync.pull_request_body(name, changes, run_url)
                    rows.append((name, moved, publish(name, checkout, stacksync.BRANCH, stacksync.TITLE, body)))
                else:
                    rows.append((name, moved, "drift (dry run)"))
            except (subprocess.CalledProcessError, OSError, ValueError) as exc:
                result.add("stack-sync-failed", f"{name}: {stacksync.describe_failure(exc, token)}")
                rows.append((name, "-", "failed"))
    result.data["rows"] = [{"repo": r, "changes": c, "outcome": o} for r, c, o in rows]
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write("## Stack sync\n\n| Repository | Moves to | Outcome |\n| --- | --- | --- |\n")
            handle.writelines(f"| {r} | {c} | {o} |\n" for r, c, o in rows)
    return _emit(result, args.json)


def _registry_json(path: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    return data


def _annotate(result: Result, github: bool) -> None:
    if github:
        from .result import github_annotations

        sys.stdout.write(github_annotations(result))


def _docs_check(args: argparse.Namespace) -> int:
    import tempfile

    from .docs import clone_trees, docs_check

    registry = _registry_json(args.registry)
    root = Path(args.root)
    with tempfile.TemporaryDirectory() as tmp:
        trees = {}
        if args.clone:
            names = [str(r["name"]) for r in registry.get("repos", []) if r.get("status") == "active"]
            names = [name for name in names if name != args.repo]
            trees = clone_trees(registry, names, Path(tmp), base=args.base)
        result = docs_check(root, registry, args.repo, trees=trees, commands=not args.no_commands)
    _annotate(result, args.github)
    return _emit(result, args.json)


def _docs_blocks(args: argparse.Namespace) -> int:
    from .docs import check_blocks, load_settings

    root = Path(args.root)
    settings = load_settings(root)
    result = check_blocks(
        root, _registry_json(args.registry), args.repo, write=args.write, exclude=settings.get("history", [])
    )
    if args.write and not args.json:
        written = result.data["written"]
        print(f"{len(written)} file(s) updated" + (f": {', '.join(written)}" if written else ""))
        return 0
    return _emit(result, args.json)


def _doc_commands(args: argparse.Namespace) -> int:
    from .docs import check_commands, load_settings

    root = Path(args.root)
    settings = load_settings(root)
    clis = (
        args.cli
        or settings.get("clis")
        or [str(r["name"]) for r in _registry_json(args.registry).get("repos", []) if r.get("kind") == "forge"]
    )
    exclude = [*settings.get("exclude", []), *settings.get("history", [])]
    result = check_commands(root, clis, exclude=exclude)
    _annotate(result, args.github)
    return _emit(result, args.json)


def _doc_links(args: argparse.Namespace) -> int:
    import tempfile

    from .docs import check_links, clone_trees, load_settings

    registry = _registry_json(args.registry)
    root = Path(args.root)
    settings = load_settings(root)
    exclude = [*settings.get("exclude", []), *settings.get("history", [])]
    with tempfile.TemporaryDirectory() as tmp:
        trees = {}
        if args.clone:
            names = [str(r["name"]) for r in registry.get("repos", []) if r.get("status") == "active"]
            trees = clone_trees(registry, [n for n in names if n != args.repo], Path(tmp), base=args.base)
        result = check_links(root, registry, args.repo, trees, exclude=exclude)
    _annotate(result, args.github)
    return _emit(result, args.json)


def _docs_touched(args: argparse.Namespace) -> int:
    from .docs import check_docs_touched

    if args.files:
        changed = args.files
    else:
        out = subprocess.run(
            ["git", "-C", args.root, "diff", "--name-only", f"{args.base_ref}...{args.head_ref}"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        changed = out.splitlines()
    body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else ""
    result = check_docs_touched(changed, body)
    _annotate(result, args.github)
    return _emit(result, args.json)


def _docs_audit(args: argparse.Namespace) -> int:
    import os
    import tempfile

    from .docs import audit_docs, sync_issues
    from .prcomment import API, _http

    raw = _registry_json(args.registry)
    registry = parse_registry(raw)
    names = args.repo or [repo.name for repo in registry.repos if repo.active]
    base = args.base.rstrip("/")
    with tempfile.TemporaryDirectory() as tmp:
        checkouts = {}
        for name in names:
            target = Path(tmp) / name
            subprocess.run(
                ["git", "clone", "--quiet", "--depth", "1", f"{base}/{registry.owner}/{name}.git", str(target)],
                check=True,
            )
            checkouts[name] = target
        result = audit_docs(raw, checkouts)
    if args.summary:
        rows = result.data["repos"]
        lines = ["## Documentation audit", "", "| Repository | Findings |", "| --- | --- |"]
        lines += [f"| {name} | {len(found) or 'clean'} |" for name, found in sorted(rows.items())]
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    if args.issues:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            raise ValueError("set GITHUB_TOKEN (or GH_TOKEN) to open audit issues")
        server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        run = os.environ.get("GITHUB_RUN_ID")
        run_url = f"{server}/{args.issues}/actions/runs/{run}" if run else ""
        actions = sync_issues(
            args.issues, result.data["repos"], owner=registry.owner, http=_http(token), api=API, run_url=run_url
        )
        result.data["issues"] = actions
    _annotate(result, args.github)
    return _emit(result, args.json)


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

    p = sub.add_parser("conventions", help="check branch names, titles, commit messages and tags")
    p.add_argument("--branch", action="append", default=[])
    p.add_argument("--title", action="append", default=[], help="a pull request title")
    p.add_argument("--commit-msg", action="append", default=[], metavar="FILE", help="a commit message file")
    p.add_argument("--tag", action="append", default=[])
    p.add_argument("--extra-type", action="append", default=[], help="a type this repository adds")
    p.add_argument("--root", default=".", help="where pyproject.toml with [tool.coreforge.conventions] is")
    common(p)
    p.set_defaults(func=_conventions)

    p = sub.add_parser("licenses", help="check the licenses of the installed Python packages")
    p.add_argument("--allow", action="append", default=[], metavar="NAME=REASON", help="a reviewed exception")
    p.add_argument("--strict", action="store_true", help="an unreadable license is an error")
    common(p)
    p.set_defaults(func=_licenses)

    p = sub.add_parser("pr-comment", help="create or update one marked pull request comment")
    p.add_argument("--repo", required=True, help="owner/name")
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--key", required=True, help="which report: the marker is <!-- coreforge:KEY -->")
    p.add_argument("--body-file", required=True)
    p.set_defaults(func=_pr_comment)

    p = sub.add_parser("source-date-epoch", help="print SOURCE_DATE_EPOCH, or the commit time")
    p.add_argument("--repo", default=".")
    p.add_argument("--commit", default="HEAD")
    p.set_defaults(func=_epoch)

    p = sub.add_parser("site-check", help="check that a site serves its pages and their assets")
    p.add_argument("url", nargs="?", help="base URL of the deployed site (HTTPS)")
    p.add_argument("--dir", help="check a built site folder instead, served on this machine (no URL)")
    p.add_argument("--base", default="/", help="with --dir: the path the host serves the site from, such as /repo/")
    p.add_argument("--page", action="append", default=[], help="a page path besides the home page")
    p.add_argument("--attempts", type=int, default=5, help="tries before failing (default 5)")
    p.add_argument("--wait", type=float, default=10.0, help="seconds between tries (default 10)")
    p.add_argument("--timeout", type=float, default=20.0, help="seconds per request (default 20)")
    common(p)
    p.set_defaults(func=_site_check)

    p = sub.add_parser("repos", help="check the repository registry and list its repositories")
    p.add_argument("--file", default="sdlc/repos.json", help="the registry (default sdlc/repos.json)")
    p.add_argument("--catalog", help="also check a hub catalog.json against the registry")
    p.add_argument("--kind", help="only repositories of this kind")
    p.add_argument("--active", action="store_true", help="leave out pending repositories")
    show = p.add_mutually_exclusive_group()
    show.add_argument("--checks", metavar="REPO", help="print the checks the main ruleset of REPO requires")
    show.add_argument("--sites", action="store_true", help="print name, title and site of each site")
    show.add_argument("--codeql", action="store_true", help="print the repositories that get CodeQL")
    common(p)
    p.set_defaults(func=_repos)

    p = sub.add_parser("arch-check", help="check a checkout's imports against the registry's layers and uses")
    p.add_argument("--repo", required=True, help="the repository's registry name")
    p.add_argument("--root", default=".", help="the checkout to read (default .)")
    p.add_argument("--registry", help="the registry (default sdlc/repos.json, else the packaged copy)")
    p.add_argument("--path", action="append", help="a directory or file to read (default src and scripts)")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_arch_check)

    p = sub.add_parser("coverage", help="compare a coverage.py JSON report with the registry's floor")
    p.add_argument("report", help="the JSON report (pytest --cov-report=json)")
    p.add_argument("--repo", required=True, help="the repository's registry name")
    p.add_argument("--registry", help="the registry (default sdlc/repos.json, else the packaged copy)")
    p.add_argument("--floor", type=float, help="use this floor instead of the registry's")
    common(p)
    p.set_defaults(func=_coverage)

    p = sub.add_parser("scorecard", help="summarise OpenSSF Scorecard JSON results (report only)")
    p.add_argument("report", nargs="+", help="scorecard --format=json files, one per repository")
    p.add_argument("--minimum", type=float, default=5, help="warn about checks below this score (default 5)")
    p.add_argument("--summary", help="append a Markdown table to this file (the job summary)")
    common(p)
    p.set_defaults(func=_scorecard)

    p = sub.add_parser("testing", help="print the test types, layer and coverage floor of each repository")
    p.add_argument("--repo", help="only this repository")
    p.add_argument("--registry", help="the registry (default sdlc/repos.json, else the packaged copy)")
    p.add_argument("--json", action="store_true", help="print JSON for sites and documentation blocks")
    p.set_defaults(func=_testing)

    p = sub.add_parser("stack-check", help="compare a checkout's Python, Quarto, runner and actions with the stack")
    p.add_argument("--registry", default="sdlc/repos.json", help="the registry with the stack section")
    p.add_argument("--repo", help="the repository's registry name, for its own stack overrides")
    p.add_argument("--root", default=".", help="the checkout to read (default .)")
    p.add_argument("--exact", action="store_true", help="every action and forge exactly as the registry pins it")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_stack_check)

    p = sub.add_parser("stack-docs", help="check or write the generated stack block of CONTRIBUTING.md")
    p.add_argument("--registry", default="sdlc/repos.json", help="the registry with the stack section")
    p.add_argument("--repo", help="the repository's registry name")
    p.add_argument("--root", default=".", help="the checkout to read (default .)")
    p.add_argument("--write", action="store_true", help="write or refresh the block")
    common(p)
    p.set_defaults(func=_stack_docs)

    p = sub.add_parser("repin", help="move every action and forge pin to the registry's stack")
    p.add_argument("--registry", default="sdlc/repos.json", help="the registry with the stack section")
    p.add_argument("--repo", help="the repository's registry name, for its own stack overrides")
    p.add_argument("--root", default=".", help="the checkout to rewrite (default .)")
    common(p)
    p.set_defaults(func=_repin)

    p = sub.add_parser("stack-sync", help="open a pull request in every repository whose pins drift from the registry")
    p.add_argument("--registry", default="sdlc/repos.json", help="the registry with the stack section")
    p.add_argument("--repo", action="append", help="only this repository (repeatable)")
    p.add_argument("--base", default="https://github.com", help="git host to clone from")
    p.add_argument("--bump-registry", action="store_true", help="also move the registry to the newest forge tags")
    p.add_argument("--self-repo", default="coreforge", help="the repository that holds the registry")
    p.add_argument("--push", action="store_true", help="push the branches and open the pull requests")
    p.add_argument("--automerge", action="store_true", help="let each pull request merge itself once green")
    p.add_argument("--summary", help="append a Markdown table to this file (e.g. $GITHUB_STEP_SUMMARY)")
    common(p)
    p.set_defaults(func=_stack_sync)

    p = sub.add_parser("doc-currency", help="check that versions stated in the documentation match their sources")
    p.add_argument("--config", default="doc-currency.toml", help="facts and statements (default doc-currency.toml)")
    p.add_argument("--root", default=".", help="the checkout to read (default .)")
    common(p)
    p.set_defaults(func=_doc_currency)

    p = sub.add_parser("evidence", help="screenshots, PDF pages as PNG and before/after diffs for a pull request")
    actions = p.add_subparsers(dest="action", required=True)
    q = actions.add_parser("capture", help="screenshot pages of a built site at each viewport and scheme")
    q.add_argument("site", help="the built site directory")
    q.add_argument("--page", action="append", help="page path inside the site (repeatable; default index.html)")
    q.add_argument("--out", required=True, help="directory for the PNG files")
    q.add_argument("--full-page", action="store_true", help="capture the whole page, not the viewport")
    common(q)
    q = actions.add_parser("compare", help="side-by-side PNGs and changed-pixel ratios of two captures")
    q.add_argument("before")
    q.add_argument("after")
    q.add_argument("--out", required=True)
    q.add_argument("--threshold", type=float, default=0.0, help="warn above this changed ratio (default 0)")
    common(q)
    q = actions.add_parser("pdf", help="the pages of a PDF as PNG files (needs pdftoppm)")
    q.add_argument("pdf")
    q.add_argument("--out", required=True)
    q.add_argument("--dpi", type=int, default=72)
    common(q)
    p.set_defaults(func=_evidence)

    p = sub.add_parser("stack-audit", help="clone every active repository and check it exactly against the stack")
    p.add_argument("--registry", default="sdlc/repos.json", help="the registry with the stack section")
    p.add_argument("--repo", action="append", help="only this repository (repeatable)")
    p.add_argument("--base", default="https://github.com", help="git host to clone from")
    p.add_argument("--no-tags", action="store_true", help="do not compare the registry with the latest tags")
    p.add_argument("--summary", help="append a Markdown table to this file (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_stack_audit)

    def registry_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--registry", default="sdlc/repos.json", help="CoreForge's registry")
        p.add_argument("--repo", help="the repository's registry name")
        p.add_argument("--root", default=".", help="the checkout to read (default .)")

    p = sub.add_parser("docs-check", help="generated blocks, doc currency, commands and links of the documentation")
    registry_args(p)
    p.add_argument("--clone", action="store_true", help="clone the other active repositories to check links to them")
    p.add_argument("--base", default="https://github.com", help="git host to clone from")
    p.add_argument("--no-commands", action="store_true", help="do not run the CLIs to check commands")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_docs_check)

    p = sub.add_parser("docs-blocks", help="check or write the generated blocks of the documentation")
    registry_args(p)
    p.add_argument("--write", action="store_true", help="write or refresh every block")
    common(p)
    p.set_defaults(func=_docs_blocks)

    p = sub.add_parser("doc-commands", help="check commands in shell code blocks against the CLIs' --help")
    registry_args(p)
    p.add_argument("--cli", action="append", default=[], help="a CLI to check (default: the forges)")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_doc_commands)

    p = sub.add_parser("doc-links", help="check links to files of the registered repositories")
    registry_args(p)
    p.add_argument("--clone", action="store_true", help="clone the other active repositories (paths only)")
    p.add_argument("--base", default="https://github.com", help="git host to clone from")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_doc_links)

    p = sub.add_parser("docs-touched", help="require a reason when code changes without documentation")
    p.add_argument("--root", default=".")
    p.add_argument("--base-ref", default="origin/main", help="the pull request base (default origin/main)")
    p.add_argument("--head-ref", default="HEAD")
    p.add_argument("--file", dest="files", action="append", default=[], help="a changed file (instead of git diff)")
    p.add_argument("--body-file", help="the pull request description")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_docs_touched)

    p = sub.add_parser("docs-audit", help="clone every active repository and check its documentation")
    p.add_argument("--registry", default="sdlc/repos.json", help="CoreForge's registry")
    p.add_argument("--repo", action="append", help="only this repository (repeatable)")
    p.add_argument("--base", default="https://github.com", help="git host to clone from")
    p.add_argument("--summary", help="append a Markdown table to this file (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--issues", metavar="OWNER/REPO", help="open, update or close one issue per repository here")
    p.add_argument("--github", action="store_true", help="also print GitHub annotations")
    common(p)
    p.set_defaults(func=_docs_audit)

    p = sub.add_parser("ci-report", help="annotations and a job summary from result JSON files")
    p.add_argument("results", nargs="+")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=_ci_report)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.stderr.write(f"coreforge {args.command}: {exc}\n")
        return EXIT_ERROR
