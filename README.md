# config-renovate

Shared Renovate presets.

| ID | Preset | Extend with | For |
| --- | --- | --- | --- |
| R1 | `default.json5` | `github>code-is-magic/config-renovate` | Any repo (incl. template-python-app and ci themselves) |
| R2 | `project.json5` | `github>code-is-magic/config-renovate:project` | Repos generated from template-python-app: adds `ignorePaths` for template-owned files |

Project repos render `minimumReleaseAge` themselves from the template's `cooldown_days` constant.

A pin Renovate can't otherwise see opts in with a marker on the line above it: a Dockerfile
`ARG <NAME>_VERSION=...`, or a whole string literal in any Python file (tag and digest update together):

```python
# renovate: datasource=docker depName=node
IMAGE = "node:24.22.3-alpine3.24@sha256:<digest>"
```

## Owner

The GitHub owner is named in one place, `OWNER` in `tools/owner.py`, and spelt out only in the files
its `FILES` list holds (the presets' `extends`, the release skill,
`REPO.md`, this README) and in template-core's files, which follow its answer `repo_owner`; `tools/resolve_presets.py` reads it from there. `make presets-check` fails on an
owner literal anywhere else. The one deliberate exception is `default.json5`'s own-tools matcher,
which accepts both owners while the fleet moves to the org (`tools/test_presets.py`). Moving this
repo is `python3 tools/owner.py set <new-owner>` in a PR merged right after the transfer, then a
release; consumers then change their `extends` to the new owner.

This repository is the organisation's working copy of the original, which stays in place until its
callers have moved (`MIGRATED_FROM.md`). Repos that have not been copied stay under the personal
account: `EXTERNAL` in `tools/owner.py` lists them (here template-core); the check does not
count those coordinates and `set` leaves them alone.

## Releasing

`make release VERSION=vX.Y.Z [ARGS=--dry-run]` on the host (the `release` skill drives it), after
the change is squash-merged and main is green: it tags main (annotated) and pushes the tag. It
is devkit-core's `dk release tag` at the devcontainer's pin (`.devcontainer/Dockerfile`). It
refuses unless main is clean, at origin and green, the version is newer than the last tag, and a
preset changed (`.github/release-rules.json`). dk's own tests cover it. Repos follow `main` until they
pin a tag (template-core plan §8).

## Working here

The repository follows [template-core](https://github.com/Richard-Lynch/template-core); [REPO.md](REPO.md) maps it and lists the
required checks. `make` lists the targets. `make check` is the template's gate. `make presets-check` (the validator,
the owner check and tests, real Renovate resolving the presets) is what CI's `lint` job runs. `make repo-check` and
`make repo-apply` diff and apply the rulesets and settings in `.github/`.
