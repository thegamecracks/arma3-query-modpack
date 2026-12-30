"""Cut a new release with an explicit version or major/minor/patch bump."""

import argparse
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path


class ReleaseError(Exception):
    """An expected failure while preparing a release."""


def capture(cmd: list[str], *, cwd: Path) -> str:
    """Run a command and return its stripped standard output."""
    result = subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)  # noqa: S603
    return result.stdout.strip()


def run(cmd: list[str], *, cwd: Path) -> None:
    """Run a command, letting its output pass through."""
    subprocess.run(cmd, cwd=cwd, check=True)  # noqa: S603


def tag_exists(tag: str, *, cwd: Path) -> bool:
    """Return whether the given git tag exists."""
    result = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"],  # noqa: S607
        cwd=cwd,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return result.returncode == 0


def format_changelog(text: str, version: str) -> str:
    """Insert an Unreleased boundary for the given release version."""
    unreleased_heading = "## [Unreleased]\n"

    if unreleased_heading not in text:
        raise ReleaseError("CHANGELOG.md has no [Unreleased] section")  # noqa: TRY003
    if f"## [{version}]" in text:
        raise ReleaseError(f"CHANGELOG.md already has an entry for {version}")  # noqa: TRY003

    release_date = datetime.now(UTC).date().isoformat()
    release_heading = f"## [{version}] - {release_date}\n"
    text = text.replace(
        unreleased_heading,
        f"{unreleased_heading}\n{release_heading}",
        1,
    )

    match = re.search(
        r"^\[Unreleased\]: ([^ \n]+)/compare/([^\n]+?)\.\.\.HEAD$",
        text,
        re.MULTILINE,
    )
    if match is None:
        raise ReleaseError("CHANGELOG.md has no [Unreleased] comparison link")  # noqa: TRY003

    base, previous = match.group(1), match.group(2)
    links = (
        f"[Unreleased]: {base}/compare/v{version}...HEAD\n"
        f"[{version}]: {base}/compare/{previous}...v{version}"
    )
    return text[: match.start()] + links + text[match.end() :]


def release(requested_version: str) -> None:
    """Prepare and commit a release for the requested version or bump."""
    root = Path(capture(["git", "rev-parse", "--show-toplevel"], cwd=Path.cwd()))

    if capture(["git", "status", "--porcelain"], cwd=root):
        raise ReleaseError("working tree must be clean before cutting a release")  # noqa: TRY003

    branch = capture(["git", "branch", "--show-current"], cwd=root)
    if not branch:
        raise ReleaseError("cannot cut a release from a detached HEAD")  # noqa: TRY003

    version_args = (
        ["--bump", requested_version]
        if requested_version in {"major", "minor", "patch"}
        else [requested_version]
    )
    next_version = capture(
        ["uv", "version", *version_args, "--dry-run", "--short"],
        cwd=root,
    )

    tag = f"v{next_version}"
    if tag_exists(tag, cwd=root):
        raise ReleaseError(f"tag {tag} already exists")  # noqa: TRY003

    changelog_path = root / "CHANGELOG.md"
    changelog = format_changelog(changelog_path.read_text(encoding="utf-8"), next_version)

    run(["uv", "version", *version_args], cwd=root)
    changelog_path.write_text(changelog, encoding="utf-8")
    run(["git", "add", "pyproject.toml", "uv.lock", "CHANGELOG.md"], cwd=root)
    run(["git", "commit", "-m", f"build: bump version to {next_version}"], cwd=root)
    run(["git", "tag", tag], cwd=root)

    print(f"\nRelease {tag} is committed and tagged. Push it with:\n")
    print(f"  git push --atomic origin {branch} {tag}")


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run the release workflow."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="Explicit version or major/minor/patch bump")
    args = parser.parse_args(argv)

    try:
        release(args.version)
    except ReleaseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        if exc.stderr:
            print(exc.stderr, file=sys.stderr, end="")

        return exc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
