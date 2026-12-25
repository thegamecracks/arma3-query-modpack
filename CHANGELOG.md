# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- (dev-only) Added `just test` to run the test suite across Python 3.11 through
  3.15.
- (dev-only) Added `just release` to bump the version, update the changelog,
  commit, and tag a new release, then print the commands to push it.

### Changed

- Replaced pydantic with the standard library to reduce install size.
- Lowered the minimum supported Python version from 3.14 to 3.11.
- Added support for Python 3.12, 3.13, and 3.15.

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

[Unreleased]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.1.1...HEAD
[1.1.1]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/thegamecracks/arma3-query-modpack/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/thegamecracks/arma3-query-modpack/releases/tag/v1.0.0
