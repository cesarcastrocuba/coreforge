# FAQ

## Why pin a commit and not a tag or a branch?

A commit cannot move. A tag can be moved and a branch moves on every merge, so a caller pinned to
either could change without a pull request. The version goes in a comment beside the commit
(`# v0.25.0`), which Dependabot reads to propose the next release.

## Why does a change to the registry not reach a repository at once?

The checks read the registry of the CoreForge release the repository pins, not the one on
`main`. A registry change reaches a caller with the next release and its repin
([Releases and pins](releases-and-pins.qmd)).

## Why is the package standard library only?

Every repository installs it, including books that run no Python of their own. Without
dependencies it installs in seconds and never conflicts with a forge's own.

## What is the difference between report-only and blocking?

A tier with `enforce: false` reports its findings in the job summary and passes; with
`enforce: true` a finding fails the job, and the ruleset of `main` requires the job
([From report-only to blocking](../guides/blocking.qmd)).

## Where do a repository's own decisions go?

To that repository's register. CoreForge records the decisions about the baseline and the package
(`CF-DEC`); a decision that spans repositories goes to the Forge Platform (`PLAT-DEC`).
