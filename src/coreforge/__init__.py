"""CoreForge: the common base of HandbookForge, DocForge and MediaForge.

Stdlib only (``coreforge.docsite`` needs the optional ``site`` extra). The modules are the shared contract (docs/contract.md):

- :mod:`coreforge.result`: ``Problem`` and ``Result``, text/JSON/annotation output, exit codes;
- :mod:`coreforge.doctor`: tool probes for ``doctor`` commands;
- :mod:`coreforge.buildinfo`: ``build-info.json`` and ``SHA256SUMS``;
- :mod:`coreforge.ci`: short CI reports in the job summary;
- :mod:`coreforge.release`: version and changelog checks before a tag;
- :mod:`coreforge.pins`: exact Git pins, remote tags, newest release;
- :mod:`coreforge.conventions`: branch, title, commit and tag rules for hooks and CI;
- :mod:`coreforge.reproducible`: ``SOURCE_DATE_EPOCH`` from the commit;
- :mod:`coreforge.prcomment`: one marked pull request comment, updated in place;
- :mod:`coreforge.licenses`: license policy for installed Python packages;
- :mod:`coreforge.site`: ``llms.txt``, ``robots.txt``, sitemap dates and head metadata of static sites;
- :mod:`coreforge.sitecheck`: a deployed site serves every page and asset;
- :mod:`coreforge.contrast`: WCAG colour contrast;
- :mod:`coreforge.arch`: imports against the registry's layers and ``uses``;
- :mod:`coreforge.coverage`: test coverage against the registry's floor;
- :mod:`coreforge.docs`: documentation checked against its owners (blocks, commands, links);
- :mod:`coreforge.currency`: versions stated in documentation match their sources;
- :mod:`coreforge.evidence`: screenshots, PDF pages and visual diffs (optional ``evidence`` extra, Playwright);
- :mod:`coreforge.docsite`: a forge's documentation site (optional ``site`` extra, Python-Markdown).
"""

__version__ = "0.21.0"
