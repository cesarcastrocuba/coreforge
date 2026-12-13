"""Architecture checks from the registry: which forges a repository's Python code may import.

The layers of the platform (``PLAT-DEC-007``) are data in ``sdlc/repos.json``: every forge has a
``layer`` and lists what it ``uses``. :func:`check_architecture` reads the imports of a checkout
with :mod:`ast` (nothing is imported or run) and reports:

- ``arch-undeclared-import``: a module imports a forge its repository does not ``use`` (or uses
  only for its documentation site, ``site_only``);
- ``arch-upward-import``: a module imports a forge of a higher layer;
- ``arch-stdlib-only``: in a repository marked ``stdlib_only`` (CoreForge), a module imports
  something outside the standard library at module level; an optional extra imports its
  dependency inside the function that needs it, or in a ``try`` that turns the ``ImportError``
  into a message naming the extra;
- ``arch-rule-missing``: a local architecture test listed in ``[tool.coreforge.arch] rules`` of
  ``pyproject.toml`` does not exist.

Rules that belong to one repository (DiagramForge's ``host`` boundary, DocForge's packs) stay as
that repository's tests; listing them in ``pyproject.toml`` lets the platform show them.
"""

from __future__ import annotations

import ast
import sys
import tomllib
from collections.abc import Iterator, Sequence
from pathlib import Path

from .repos import Registry
from .result import Problem, Result

DEFAULT_PATHS = ("src", "scripts")


def _module_name(repo: str) -> str:
    return repo.replace("-", "_")


def _imports(tree: ast.Module) -> Iterator[tuple[str, int, bool]]:
    """Every absolute import as (module, line, unguarded at module level), skipping ``TYPE_CHECKING``."""

    def walk(nodes: Sequence[ast.stmt], top: bool) -> Iterator[tuple[str, int, bool]]:
        for node in nodes:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    yield alias.name, node.lineno, top
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    yield node.module, node.lineno, top
            elif isinstance(node, ast.If) and _is_type_checking(node.test):
                yield from walk(node.orelse, top)
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                yield from walk(node.body, False)
            elif isinstance(node, ast.ClassDef):
                yield from walk(node.body, top)
            elif isinstance(node, ast.Try) and _catches_import_error(node):
                # The module of an optional extra: it says which extra to install if the import fails.
                yield from walk(node.body, False)
                for handler in node.handlers:
                    yield from walk(handler.body, top)
                yield from walk(node.orelse, top)
                yield from walk(node.finalbody, top)
            else:
                for field in ("body", "orelse", "finalbody"):
                    yield from walk(getattr(node, field, []) or [], top)
                for handler in getattr(node, "handlers", []) or []:
                    yield from walk(handler.body, top)
                for case in getattr(node, "cases", []) or []:
                    yield from walk(case.body, top)

    yield from walk(tree.body, True)


def _catches_import_error(node: ast.Try) -> bool:
    names: set[str] = set()
    for handler in node.handlers:
        kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
        names.update(kind.id for kind in kinds if isinstance(kind, ast.Name))
    return bool(names & {"ImportError", "ModuleNotFoundError"})


def _is_type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def local_rules(root: Path) -> list[str]:
    """The local architecture tests ``pyproject.toml`` lists under ``[tool.coreforge.arch]``."""

    path = root / "pyproject.toml"
    if not path.is_file():
        return []
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rules = data.get("tool", {}).get("coreforge", {}).get("arch", {}).get("rules", [])
    return [str(rule) for rule in rules]


def check_architecture(
    root: Path,
    registry: Registry,
    repo: str,
    *,
    paths: Sequence[str] | None = None,
) -> Result:
    """Check the imports under ``paths`` of the checkout at ``root`` against ``repo``'s entry."""

    result = Result(command="arch-check", product=repo)
    try:
        entry = registry.get(repo)
    except KeyError:
        result.problems.append(Problem("arch-registry", f"{repo} is not in the registry"))
        return result
    forges = {_module_name(name): name for name in registry.forges()}
    own = _module_name(repo)
    allowed = {_module_name(name) for name in entry.code_uses}
    rank = registry.layer_rank(repo)
    scanned = [root / path for path in (paths or DEFAULT_PATHS) if (root / path).exists()]
    files = 0
    imported: set[str] = set()
    for base in scanned:
        for path in sorted(base.rglob("*.py") if base.is_dir() else [base]):
            files += 1
            label = path.relative_to(root).as_posix()
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=label)
            except SyntaxError as exc:
                result.problems.append(Problem("arch-syntax", f"cannot parse: {exc.msg}", file=label, line=exc.lineno))
                continue
            for module, line, top in _imports(tree):
                name = module.split(".")[0]
                if name in forges and name != own:
                    imported.add(forges[name])
                    used_rank = registry.layer_rank(forges[name])
                    if rank is not None and used_rank is not None and used_rank > rank:
                        result.problems.append(
                            Problem(
                                "arch-upward-import",
                                f"imports {name}, a higher layer than {entry.layer}",
                                file=label,
                                line=line,
                            )
                        )
                    elif name not in allowed:
                        result.problems.append(
                            Problem(
                                "arch-undeclared-import",
                                f"imports {name}, which the registry does not list in {repo}'s uses",
                                file=label,
                                line=line,
                            )
                        )
                elif entry.stdlib_only and top and name != own and name not in sys.stdlib_module_names:
                    result.problems.append(
                        Problem(
                            "arch-stdlib-only",
                            f"imports {module} at module level; {repo} uses only the standard library "
                            "(import an extra's dependency inside a function, or in a try/except ImportError naming the extra)",
                            file=label,
                            line=line,
                        )
                    )
    rules = local_rules(root)
    for rule in rules:
        if not (root / rule).is_file():
            result.problems.append(
                Problem(
                    "arch-rule-missing",
                    f"[tool.coreforge.arch] lists {rule}, which does not exist",
                    file="pyproject.toml",
                )
            )
    result.data.update(
        {
            "repo": repo,
            "layer": entry.layer,
            "files": files,
            "imports": sorted(imported),
            "allowed": sorted(used for used in entry.code_uses if _module_name(used) in forges),
            "rules": rules,
        }
    )
    return result
