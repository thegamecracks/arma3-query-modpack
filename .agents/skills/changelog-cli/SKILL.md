---
name: changelog-cli
description: >
  Use when adding, editing, formatting, or releasing entries in a Keep a
  Changelog CHANGELOG.md, including recording a change under Unreleased,
  cutting a version release, or maintaining comparison links with the
  `changelog` CLI.
---

# Changelog CLI

The `changelog` command comes from the `keep-a-changelog` package. If it is
missing, ask before installing it globally with
`npm install -g keep-a-changelog` (or `bun add -g keep-a-changelog`). Read
`changelog --help` for the installed version's flags.

## Always use markdownlint formatting

Pass `--format markdownlint` on every invocation. The default `compact` format
removes blank lines after headings and list headings, rewriting the whole file
into a noisy diff. With markdownlint formatting, an unchanged file round-trips
byte-for-byte.

The repository URL and version links are read from `.git/config`, so omit
`--url`. Use `--url` only when origin is missing, or `--no-url` for a changelog
that deliberately keeps plain version headings without links.

## Add entries

Add entries to `[Unreleased]` with repeated change flags:

```bash
changelog --format markdownlint \
  --added "New feature" \
  --changed "Updated behavior" \
  --fixed "Fixed bug"
```

Use `--interactive` to enter changes one at a time, or `--dry-run` to print the
result without writing it. Entries may use other flags: `--deprecated`,
`--removed`, and `--security`.

Only add entries for user-visible changes. If a change belongs to a feature
already listed under `[Unreleased]`, fold significant changes into that
feature's entry and skip minor changes such as bug fixes.

## Release a version

Release the unreleased section with an explicit version:

```bash
changelog --format markdownlint --release --version 1.2.0
```

The version is passed with `--version`; positional versions are rejected.
`--release` replaces the `[Unreleased]` heading and removes the empty section.
If the repository keeps an empty `[Unreleased]` at the top, restore it after
releasing:

```bash
changelog --format markdownlint --create none
```

Tags default to a `v` prefix (`v1.2.0`). Pass `--no-v-prefix` only when the
repository tags bare versions. Preview the release first with `--dry-run` when
the release date, tag prefix, or links matter.

## Verify the result

Run `git diff -- CHANGELOG.md` and check that only the intended entries,
heading, date, and comparison links changed. Keep the diff free of unrelated
formatting changes. If the repository validates changelogs in CI or a release
workflow, run that check or mimic it with `parse-changelog CHANGELOG.md <version>`
before committing.
