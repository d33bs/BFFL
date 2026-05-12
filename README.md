# BFFL

A **“best friend for [bio]life”** within the Way Lab.

This project indexes local image files into per-project manifests, generates thumbnails, and serves a lightweight `/file-explorer-service` API for local browsing.

Think of it as a fun, scrappy sidekick for your image data:
- local-first by default
- metadata-forward for searching/filtering
- BFF-compatible so your browser UI stays familiar
- for biofiles, for local workflows, for [bio]life

## Requirements

- Python
- `uv`
- `nvm` (for frontend workflows)

## Quickstart

```bash
uv sync
poe init-project
```

Add image files under `data/images/` (or change roots in `config/local.yaml`), then:

```bash
poe index
```

## Run service (one command)

```bash
poe run-local
```

The task prints access URLs when it starts. Main endpoints:

```bash
curl <health-url-printed-by-run-local>
```

Optional API key protection:

```bash
export BFLB_API_KEY="change-me"
curl -H "x-api-key: change-me" <health-url-printed-by-run-local>
```

Optional runtime config selection:

```bash
export BFLB_CONFIG="config/rxrx19a.yaml"
poe run-local
```

## Run full frontend experience (one command)

```bash
poe run-all
```

This starts:
- backend API
- BioFile Finder web frontend

Note: the backend API is kept on the expected Localhost datasource port by default.

If `external/biofile-finder` or its dependencies are missing, the task auto-runs clone/install first.

`poe run-all` performs a lightweight nvm preflight automatically:
- loads `nvm`
- runs `nvm install` and `nvm use` for `.nvmrc`
- verifies runtime compatibility before startup
- bootstraps manifests from one or many project configs in `config/*.yaml`

If nvm is missing, it exits early with setup instructions.

## Load One or Many Datasets

Drop in one or many config files under `config/` and run:

```bash
poe reload-data
```

`reload-data` uses a project state fingerprint (`.state.json`) to diff current files against
the last indexed state, and only reindexes projects that changed.

This diff check + reindex behavior runs automatically inside `poe run-all`.

Then start everything:

```bash
poe run-all
```

For a fast capped full-stack smoke test:

```bash
poe run-all-fast
```

Useful overrides:

```bash
# load exactly one dataset config
BFLB_CONFIG=config/rxrx19a.yaml poe reload-data

# load many configs matching a glob
BFLB_CONFIG_GLOB='config/*.yaml' poe reload-data

# force a full refresh even if manifests already exist
BFLB_REINDEX=1 poe reload-data
```

Run diff-based reindex in the background:

```bash
poe reindex-worker-start
poe reindex-worker-status
poe reindex-worker-stop
```

Optional interval override (seconds):

```bash
BFLB_REINDEX_INTERVAL=120 poe reindex-worker-start
```

Optional index caps for testing:

```bash
# deterministic cap (stable diff behavior)
BFLB_MAX_INDEX_FILES=500 poe reload-data

# faster early-stop cap (may trigger reindex more often)
BFLB_MAX_INDEX_FILES=500 BFLB_FAST_CAP_STOP=1 poe reload-data

# convenience fast smoke-test task
poe reload-data-fast
```


## BioFile Finder integration

```bash
poe clone-bff
poe install-bff
poe run-bff-desktop
```

In BioFile Finder, select `Data Source -> Localhost`.

## Project metadata templates

Each project has a metadata template at:

```text
data/projects/<project-name>.json
```

The template always includes `project_name` and can be extended with any custom metadata fields for your lab/team.

## Common commands

```bash
poe sync        # sync environment
poe lock        # refresh lockfile
poe format      # format code
poe lint        # lint code
poe test        # run tests
poe check       # lint + tests
poe prepare-data  # init-project + index + thumbs (thumbs optional)
```

## Logging

CLI tasks emit structured logs (timestamp, level, module, message). Example:

```text
2026-05-12 10:00:00,000 | INFO | biofile_local_browser.index | index complete: rows=42 ...
```
