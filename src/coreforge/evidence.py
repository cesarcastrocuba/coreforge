"""Visual evidence for pull requests: page screenshots, PDF pages as PNG and before/after diffs.

HandbookForge (preview and audit scripts) and DocForge (brand parity script) each took screenshots
and compared them their own way. A visual change should come with the same evidence everywhere: the
pages at fixed viewports in light and dark, a side-by-side image of each changed page and the share
of changed pixels. DiagramForge's ``compare`` command is a different job (a redrawn diagram beside
the original picture, scaled to one height, without a diff), and DiagramForge imports no forge, so
it does not use this module.

- :func:`serve`: a local HTTP server for a built site (pages that fetch their own assets need it);
- :func:`capture`: screenshot pages at each viewport and colour scheme, named
  ``<page>.<viewport>.<scheme>.png`` (:func:`screenshot_name`);
- :func:`compare`: for every screenshot name two captures share, a side-by-side PNG and the changed
  pixel ratio, written with a ``compare.json`` report;
- :func:`contact_sheet`: several images on one labelled sheet;
- :func:`pdf_to_png`: the pages of a PDF as PNG files, with Poppler's ``pdftoppm``.

The browser work needs Playwright and its Chromium (``pip install "coreforge[evidence]"`` and
``playwright install chromium``); the pixel work runs inside that browser, so nothing else is
needed. ``pdf_to_png`` needs ``pdftoppm`` on ``PATH``. Imports stay lazy: the rest of CoreForge keeps
no dependency.

``coreforge evidence capture SITE --page index.html --out shots`` and
``coreforge evidence compare BEFORE AFTER --out diff`` run the same steps from a workflow.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

VIEWPORTS: Mapping[str, tuple[int, int]] = {"desktop": (1440, 900), "phone": (390, 844)}
SCHEMES: tuple[str, ...] = ("light", "dark")

_COMPARE_SCRIPT = """async ([a, b]) => {
  const load = async s => createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob());
  const [x, y] = await Promise.all([load(a), load(b)]);
  const w = Math.max(x.width, y.width), h = Math.max(x.height, y.height);
  const read = (image) => { const c = new OffscreenCanvas(w, h); const g = c.getContext('2d');
    g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.drawImage(image, 0, 0); return g.getImageData(0, 0, w, h).data; };
  const p = read(x), q = read(y); let changed = 0;
  for (let i = 0; i < p.length; i += 4)
    if (p[i] !== q[i] || p[i + 1] !== q[i + 1] || p[i + 2] !== q[i + 2]) changed++;
  const gap = 16, label = 28, c = document.createElement('canvas');
  c.width = w * 2 + gap; c.height = h + label;
  const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#111'; g.font = 'bold 18px sans-serif';
  g.fillText('Before', 8, 20); g.fillText('After', w + gap + 8, 20);
  g.drawImage(x, 0, label); g.drawImage(y, w + gap, label);
  return {changed, total: w * h, png: c.toDataURL('image/png').split(',')[1]};
}"""

_SHEET_SCRIPT = """async data => {
  const images = await Promise.all(data.frames.map(async ([label, s]) => [label,
    await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob())]));
  const w = data.width, h = Math.round(images[0][1].height * w / images[0][1].width), label = 24, cols = data.columns;
  const c = document.createElement('canvas');
  c.width = cols * w; c.height = Math.ceil(images.length / cols) * (h + label);
  const x = c.getContext('2d'); x.fillStyle = '#ffffff'; x.fillRect(0, 0, c.width, c.height);
  x.fillStyle = '#111111'; x.font = '14px sans-serif';
  images.forEach(([text, image], i) => { const left = i % cols * w, top = Math.floor(i / cols) * (h + label);
    x.fillText(text, left + 6, top + 17); x.drawImage(image, left, top + label, w, h); });
  return c.toDataURL('image/png').split(',')[1];
}"""


class EvidenceError(RuntimeError):
    """A capture or comparison could not run."""


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - the base class's name
        pass


@contextmanager
def serve(root: Path) -> Iterator[str]:
    """Serve ``root`` on a free local port; yields the base URL with a trailing slash."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(root)))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def screenshot_name(page: str, viewport: str, scheme: str) -> str:
    """``chapters/intro.html`` at ``phone`` in ``dark`` -> ``chapters--intro.phone.dark.png``."""

    stem = page.removesuffix(".html").strip("/").replace("/", "--") or "index"
    return f"{stem}.{viewport}.{scheme}.png"


def _b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


@contextmanager
def _browser() -> Iterator[Any]:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found,unused-ignore]
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise EvidenceError('Playwright is not installed: pip install "coreforge[evidence]"') from exc
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser
        finally:
            browser.close()


def capture(
    base_url: str,
    pages: Sequence[str],
    output: Path,
    *,
    viewports: Mapping[str, tuple[int, int]] = VIEWPORTS,
    schemes: Sequence[str] = SCHEMES,
    settle_ms: int = 300,
    full_page: bool = False,
) -> list[Path]:
    """Screenshot each page (relative to ``base_url``) at every viewport and scheme."""

    output.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    base = base_url if base_url.endswith("/") else base_url + "/"
    with _browser() as browser:
        for viewport, (width, height) in viewports.items():
            for scheme in schemes:
                context = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme)
                tab = context.new_page()
                for page in pages:
                    tab.goto(base + page.lstrip("/"), wait_until="load")
                    tab.evaluate("document.fonts.ready")
                    tab.wait_for_timeout(settle_ms)
                    target = output / screenshot_name(page, viewport, scheme)
                    tab.screenshot(path=str(target), full_page=full_page)
                    written.append(target)
                context.close()
    return written


def compare(before: Path, after: Path, output: Path) -> dict[str, dict[str, Any]]:
    """Side-by-side PNGs and changed-pixel ratios for the PNG names both directories hold."""

    names = sorted({p.name for p in before.glob("*.png")} & {p.name for p in after.glob("*.png")})
    if not names:
        raise EvidenceError("the two captures share no screenshot")
    output.mkdir(parents=True, exist_ok=True)
    report: dict[str, dict[str, Any]] = {}
    with _browser() as browser:
        page = browser.new_page()
        for name in names:
            result = page.evaluate(_COMPARE_SCRIPT, [_b64(before / name), _b64(after / name)])
            (output / name).write_bytes(base64.b64decode(result.pop("png")))
            result["ratio"] = round(result["changed"] / result["total"], 6) if result["total"] else 0.0
            report[name] = result
    (output / "compare.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def contact_sheet(frames: Sequence[tuple[str, Path]], path: Path, *, width: int = 360, columns: int = 5) -> Path:
    """Put labelled images on one sheet, ``columns`` wide, each scaled to ``width`` pixels."""

    if not frames:
        raise EvidenceError("a contact sheet needs at least one image")
    payload = {"frames": [(label, _b64(image)) for label, image in frames], "width": width, "columns": columns}
    with _browser() as browser:
        encoded = browser.new_page().evaluate(_SHEET_SCRIPT, payload)
    path.write_bytes(base64.b64decode(encoded))
    return path


def pdf_to_png(
    pdf: Path, output: Path, *, dpi: int = 72, first: int | None = None, last: int | None = None
) -> list[Path]:
    """The pages of ``pdf`` as ``<stem>-<n>.png`` in ``output``, drawn by ``pdftoppm``."""

    tool = shutil.which("pdftoppm")
    if tool is None:
        raise EvidenceError("pdftoppm (Poppler) is not on PATH")
    output.mkdir(parents=True, exist_ok=True)
    command = [tool, "-png", "-r", str(dpi)]
    if first is not None:
        command += ["-f", str(first)]
    if last is not None:
        command += ["-l", str(last)]
    subprocess.run([*command, str(pdf), str(output / pdf.stem)], check=True, capture_output=True)
    return sorted(output.glob(f"{pdf.stem}-*.png"))
