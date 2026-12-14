# HANDOFF: oci-observability-tools

Updated: 2026-12-14 from `main` at `0421ba34e16551f178682322de1db4c3df906dc0`. Facts below were read from the repo and GitHub on that date; anything not found is marked unknown.

## Purpose
- Multi-harness plugin and skill pack for Oracle Cloud Infrastructure (OCI) Observability & Management
- Repo: adibirzu/oci-observability-tools (public); default branch `main`.

## Done
- Latest commit on `main`: 2026-12-14 feat(e2e): OCD-640 OCD-660 OCD-840 add offline triple-sink contracts (#5)
- Recent history:
  - 0421ba3 2026-12-14 feat(e2e): OCD-640 OCD-660 OCD-840 add offline triple-sink contracts (#5)
  - 6399c83 2026-11-17 Merge pull request #4 from adibirzu/consolidate/adi2-20261117-skills-main063-prd20
  - 5a263d6 2026-10-12 docs: refresh generated observability knowledge (#3)
  - 0c29c1c 2026-10-12 Merge pull request #2 from adibirzu/docs/observability-skills-evidence
  - 6163313 2026-10-12 Merge branch 'main' into docs/observability-skills-evidence

## Next
1. Read `HANDOVER.md` (2026-12-13 Wave-2 E2E audit): it records runtime Collector validation and correlated readback as the remaining follow-up (lines 31-33 and 60-61). The owner must confirm whether that is still current; no NEXT.md or open PR was found.

## Branch and PR
- Base: `main` at `0421ba34e16551f178682322de1db4c3df906dc0`.
- Open PRs:
  - none
- Open issues (up to 10):
  - none

## Resume
Prerequisites (from `README.md` lines 175-182 and 238): Python 3.10 or newer, a virtual environment with the development packages, and shellcheck.

```sh
git clone https://github.com/adibirzu/oci-observability-tools.git && cd oci-observability-tools
# use a Python 3.10 or newer interpreter (pyproject.toml requires it); if python3 is older, name one explicitly, e.g. python3.11
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -e ".[dev]"
make check
make test
make build
```
- CI workflows: ci.yml.

## Do not repeat
- `HANDOVER.md` (lines 35-49) records the failed attempts and the passing checks, including a passing `make check` (lines 63-64) on 2026-12-13. That is historical evidence for that revision, not a result for the base commit above.

## Model or lane
- Follow fleet policy: the author and the reviewer come from different model families; Adi decides merges and deploys.
- Repo-specific model rules: see `AGENTS.md` and `CLAUDE.md`.

## Pointers
- Status owner: unknown.
- Detailed record: `HANDOVER.md`; this file is the short resume index.
- Other state files present: `CHANGELOG.md`, `AGENTS.md`, `CLAUDE.md`.
- Re-check with `python3 -I <path to harness-library>/tools/hl-handoff-audit.py --check --repo <path to this checkout>`.
