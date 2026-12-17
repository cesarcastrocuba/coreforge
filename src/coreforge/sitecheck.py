"""Check a deployed site from outside: every page and every local asset it loads is served.

A build can be complete on disk and still be published without some files (a host leaves out
hidden paths, for example); the pages then answer 200 and load without styles or scripts.
:func:`check_site` fetches each page as a reader's browser would and requests each stylesheet,
script and image the page loads from its own origin. A new deployment gets a bounded number of
attempts to be served. ``coreforge site-check URL --page PATH`` runs it in a workflow.

Problems: ``site-page-missing`` and ``site-asset-missing`` (errors), and ``site-mixed-content``
(error, a security rule of ``PLAT-DEC-007``): an HTTPS page that loads a stylesheet, script or
image over plain HTTP, which browsers block or flag. A URL that is not HTTPS
(``http`` only for ``localhost``) raises :class:`SiteCheckError`: the check cannot run.

:func:`check_built_site` runs the same check on a built site before it is deployed
(``coreforge site-check --dir _site --base /repo/``): the folder is served on this machine under
the path the host will serve it from, so a pull request finds a missing stylesheet or page before
the merge instead of after the deployment (``CF-DEC-015``). Assets outside that path belong to
other sites of the same host and are not requested.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable, Sequence
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .result import Result

ASSET_ATTRIBUTES = {"link": "href", "script": "src", "img": "src", "source": "src"}
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
USER_AGENT = "coreforge-site-check"
# A <link> whose file the browser loads; canonical, alternate and other links are not checked.
LOADED_LINKS = {"stylesheet", "icon", "apple-touch-icon", "manifest", "preload", "modulepreload"}

Fetch = Callable[[str, float], tuple[int, bytes]]


class SiteCheckError(Exception):
    """The check itself could not run: a URL that is not allowed or a host that cannot be reached."""


class _SameOriginRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        if _origin(newurl) != _origin(req.full_url):
            raise HTTPError(newurl, code, "redirect to another origin", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Assets(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attribute = ASSET_ATTRIBUTES.get(tag)
        values = dict(attrs)
        if tag == "link" and not set((values.get("rel") or "").lower().split()) & LOADED_LINKS:
            return
        value = values.get(attribute) if attribute else None
        if value:
            self.targets.append(value)


def _origin(url: str) -> tuple[str, str]:
    parts = urlsplit(url)
    return parts.scheme, parts.netloc


def require_allowed(url: str) -> None:
    """HTTPS, or plain HTTP to this machine only (a local preview)."""

    parts = urlsplit(url)
    if parts.scheme == "https" and parts.hostname:
        return
    if parts.scheme == "http" and parts.hostname in LOOPBACK:
        return
    raise SiteCheckError(f"site URL must use HTTPS: {url}")


def fetch(url: str, timeout: float) -> tuple[int, bytes]:
    """The HTTP status and body of ``url``; redirects only within the same origin."""

    opener = build_opener(_SameOriginRedirects)
    request = Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310 - scheme checked by require_allowed
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, b""
    except (URLError, TimeoutError, OSError) as error:
        raise SiteCheckError(f"cannot reach {url}: {error}") from error


def local_assets(page_url: str, html: str) -> list[str]:
    """Absolute URLs of the stylesheets, scripts and images a page loads from its own origin."""

    parser = _Assets()
    parser.feed(html)
    found: list[str] = []
    for target in parser.targets:
        absolute = urldefrag(urljoin(page_url, target)).url
        if _origin(absolute) == _origin(page_url) and absolute not in found:
            found.append(absolute)
    return found


def insecure_assets(page_url: str, html: str) -> list[str]:
    """The stylesheets, scripts and images an HTTPS page loads over plain HTTP, from any origin."""

    if urlsplit(page_url).scheme != "https":
        return []
    parser = _Assets()
    parser.feed(html)
    found: list[str] = []
    for target in parser.targets:
        absolute = urldefrag(urljoin(page_url, target)).url
        if urlsplit(absolute).scheme == "http" and absolute not in found:
            found.append(absolute)
    return found


def _once(base: str, pages: Sequence[str], timeout: float, get: Fetch, product: str, scope: str = "") -> Result:
    result = Result(command="site-check", product=product)
    skipped: set[str] = set()
    statuses: dict[str, int] = {}
    for page in pages:
        url = urljoin(base, page)
        status, body = get(url, timeout)
        if status != 200:
            result.add("site-page-missing", f"{status} {url}", file=page or "/")
            continue
        html = body.decode("utf-8", errors="replace")
        for insecure in insecure_assets(url, html):
            result.add("site-mixed-content", f"{insecure} is loaded over HTTP by {url}", file=page or "/")
        for asset in local_assets(url, html):
            if scope and not asset.startswith(scope):
                skipped.add(asset)
                continue
            if asset not in statuses:
                statuses[asset] = get(asset, timeout)[0]
            if statuses[asset] != 200:
                result.add(
                    "site-asset-missing",
                    f"{statuses[asset]} {asset} (loaded by {url})",
                    file=page or "/",
                )
    result.data.update({"pages": len(pages), "assets": len(statuses)})
    if scope:
        result.data["outside"] = len(skipped)
    return result


def check_site(
    base_url: str,
    pages: Sequence[str] = ("",),
    *,
    attempts: int = 5,
    wait: float = 10.0,
    timeout: float = 20.0,
    product: str = "coreforge",
    get: Fetch = fetch,
    sleep: Callable[[float], None] = time.sleep,
) -> Result:
    """Check ``pages`` (paths relative to ``base_url``; ``""`` is the home page) and their assets.

    Tries up to ``attempts`` times, ``wait`` seconds apart, and returns the last result;
    ``data`` has ``pages``, ``assets`` and ``attempts``.
    """

    require_allowed(base_url)
    if attempts < 1:
        raise SiteCheckError("attempts must be at least 1")
    base = base_url if base_url.endswith("/") else base_url + "/"
    for attempt in range(1, attempts + 1):
        result = _once(base, pages, timeout, get, product)
        result.data["attempts"] = attempt
        if result.ok or attempt == attempts:
            return result
        sleep(wait)
    raise AssertionError("unreachable")


def normalize_base(base_path: str) -> str:
    """``/repo/`` from ``repo``, ``/repo`` or ``/``: the path the host serves the site from."""

    parts = [part for part in base_path.strip().split("/") if part]
    if any(part in {".", ".."} for part in parts):
        raise SiteCheckError(f"base path must not contain . or ..: {base_path}")
    return "/" + "".join(f"{part}/" for part in parts)


class _BuiltSite(SimpleHTTPRequestHandler):
    """Serves the built folder under ``base`` only; anything else answers 404, as a host would."""

    base = "/"

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if not clean.startswith(self.base) and clean + "/" != self.base:
            return str(Path(self.directory) / ".coreforge-outside-base" / "missing")
        return super().translate_path("/" + clean[len(self.base) :])

    def list_directory(self, path: str | os.PathLike[str]) -> None:
        # A host answers 404 for a folder without index.html; it never lists files.
        self.send_error(404)
        return None

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - signature of the base class
        return


def check_built_site(
    site_dir: str | Path,
    pages: Sequence[str] = ("",),
    *,
    base_path: str = "/",
    timeout: float = 20.0,
    product: str = "coreforge",
) -> Result:
    """Check a built site folder as :func:`check_site` checks the deployed one, served on this machine.

    ``base_path`` is the path the host serves the site from (``/repo/`` for a GitHub Pages project
    site), so root-relative links resolve as they will once deployed. ``data`` has ``pages``,
    ``assets``, ``outside`` (assets of other sites on the same host, not requested) and ``base``.
    """

    root = Path(site_dir)
    if not (root / "index.html").is_file():
        raise SiteCheckError(f"no index.html in {root}")
    base = normalize_base(base_path)
    handler = type("BuiltSite", (_BuiltSite,), {"base": base})
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(root)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        result = _once(origin + base, pages, timeout, fetch, product, scope=origin + base)
    finally:
        server.shutdown()
        server.server_close()
    result.data.update({"attempts": 1, "base": base, "dir": str(root)})
    return result
