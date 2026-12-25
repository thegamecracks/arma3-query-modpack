# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Added the `filter` subcommand to check installed Mods and Creator DLCs against
  a server's signature allowlist.
- Added an explicit `query` subcommand; the legacy top-level `HOST[:PORT]`
  invocation remains supported as an alias.

### Changed

- The `filter` subcommand now reads Key names from Signature file contents
  instead of filenames, debug-logging any mismatches.

### Fixed

- The `filter` subcommand no longer excludes Mods for orphaned Signature files
  that do not correspond to an Addon file.

## [1.2.0] - 2026-12-25

### Added

- Added support for Python 3.11-3.13 (or in other words, lowered the minimum
  Python version to 3.11).
- (dev-only) Added Justfile recipes
  - `just test`: runs the test suite across Python 3.11-3.15
  - `just clean`: removes the `.venvs/` test suite environments
  - `just release`: prepares and tags a new release to be pushed

### Changed

- Replaced pydantic with standard library to reduce install size by 7 MiB and
  remove platform-dependent dependencies. I just like pydantic you know? If we
  need to deserialize stuff, I'm trying msgspec since that's 0.5 MiB.

## [1.1.1] - 2026-12-24

### Added

- Disclaimer in the README noting that the source code and tests are vibe coded.

### Changed

- (refactor) Applied functional style conventions across modules.
- (refactor) Made dataclasses keyword-only.
- (refactor) Renamed module loggers to `log`.
- (style) Added blank lines around control flow.

## [1.1.0] - 2026-12-24

### Added

- Terminal demo in readme with [VHS](https://github.com/charmbracelet/vhs)

### Changed

- Updated README installation instructions to show PyPI.
- (refactor) Moved SRV resolution and address parsing/formatting to the
  `Address` module.
- (refactor) Unified omitted-entry reporting across all output formats.
- (refactor) Consolidated Modpack classification so all formatters share the
  same Mod and Creator DLC handling.

### Fixed

- Undefined Steam ID Mods are no longer reported twice when omitted.
- Omitted Creator DLCs are now reported as Creator DLCs instead of Mods.

## [1.0.0] - 2026-12-24

This is the first release of arma3-query-modpack! 🎉

[Unreleased]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/thegamecracks/arma3-query-modpack/releases/tag/v1.0.0
