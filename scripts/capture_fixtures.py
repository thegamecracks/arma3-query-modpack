"""Capture live Arma 3 server A2S responses into test fixtures.

Run with ``uv run python scripts/capture_fixtures.py``.
"""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

from little_a2s import Arma3Rules, AsyncA2S, ClientEventRules

SERVERS: dict[str, tuple[str, int]] = {
    "arma": ("arma.thegamecracks.xyz", 2303),
    "wh": ("wh.thegamecracks.xyz", 2307),
    "ia1": ("ia1.420thdelta.net", 2303),
}
REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
TIMEOUT = 3.0


def encode_rules(rules: ClientEventRules) -> bytes:
    """Encode a rules mapping in the A2S_RULES response body format."""
    data = bytearray(len(rules).to_bytes(2, "little"))
    for key, value in rules.items():
        data.extend(key)
        data.append(0)
        data.extend(value)
        data.append(0)
    return bytes(data)


async def capture_server(slug: str, host: str, port: int) -> bool:
    """Capture one server's fixtures, returning whether it succeeded."""
    try:
        async with asyncio.timeout(TIMEOUT):
            async with AsyncA2S.from_addr(host, port) as client:
                info = await client.info()
                rules = await client.rules()

        parsed = Arma3Rules.from_rules(rules)

        directory = FIXTURES_DIR / slug
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "info.json").write_text(
            json.dumps(asdict(info), indent=2) + "\n",
            encoding="utf-8",
        )
        (directory / "rules.bin").write_bytes(encode_rules(rules))
    except Exception as e:  # noqa: BLE001
        print(f"{slug}: failed: {type(e).__name__}: {e}", file=sys.stderr)
        return False

    relative_dir = directory.relative_to(REPO_ROOT)
    print(
        f"{slug}: {len(parsed.mods)} mods, {len(parsed.signatures)} signatures -> {relative_dir}",
    )
    return True


async def main() -> int:
    """Capture all configured servers concurrently and return the exit code."""
    async with asyncio.TaskGroup() as task_group:
        tasks = [
            task_group.create_task(capture_server(slug, host, port))
            for slug, (host, port) in SERVERS.items()
        ]

    return 0 if all(task.result() for task in tasks) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
