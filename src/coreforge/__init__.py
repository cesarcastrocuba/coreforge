"""CoreForge: the common base of HandbookForge, DocForge and MediaForge.

Stdlib only. The modules are the shared contract (docs/contract.md):

- :mod:`coreforge.result`: ``Problem`` and ``Result``, text/JSON/annotation output, exit codes;
- :mod:`coreforge.doctor`: tool probes for ``doctor`` commands;
- :mod:`coreforge.buildinfo`: ``build-info.json`` and ``SHA256SUMS``;
- :mod:`coreforge.ci`: short CI reports in the job summary;
- :mod:`coreforge.release`: version and changelog checks before a tag;
- :mod:`coreforge.pins`: exact Git pins, remote tags, newest release.
"""

__version__ = "0.2.0"
