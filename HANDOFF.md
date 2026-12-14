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
1. unknown: no NEXT.md, STATUS.md or open PR found; the owner must state the next step here.

## Branch and PR
- Base: `main` at `0421ba34e16551f178682322de1db4c3df906dc0`.
- Open PRs:
  - none
- Open issues (up to 10):
  - none

## Resume
```sh
git clone https://github.com/adibirzu/oci-observability-tools.git && cd oci-observability-tools
make check
make test
make build
python3 -m pytest
```
- CI workflows: ci.yml.

## Do not repeat
- unknown: no record of failed attempts or already-green checks was found in the repo.

## Model or lane
- Follow fleet policy: the author and the reviewer come from different model families; Adi decides merges and deploys.
- Repo-specific model rules: see `AGENTS.md` and `CLAUDE.md`.

## Pointers
- Status owner: unknown.
- Other state files present: `CHANGELOG.md`, `AGENTS.md`, `CLAUDE.md`.
- Re-check with `python3 -I tools/hl-handoff-audit.py --check --repo .` from harness-library.
