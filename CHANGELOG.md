# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
