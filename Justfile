versions := "3.11 3.12 3.13 3.14 3.15"

default: test

# Run the test suite on all supported Python versions, or on one version.
test version="":
    #!/usr/bin/env bash
    set -euo pipefail
    matrix="{{version}}"
    if [[ -z "$matrix" ]]; then
        matrix="{{versions}}"
    fi
    for version in $matrix; do
        uv python install "$version"
        UV_PROJECT_ENVIRONMENT=".venvs/$version" uv run --python "$version" pytest -q --tb=short
    done

# Remove the per-version test environments.
clean:
    rm -rf .venvs
