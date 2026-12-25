<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Before you start work, read [norms/repos.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md). Also read each norm the task touches: [norms/ci.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/ci.md) for a workflow or CI change, [norms/prose.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/prose.md) for prose you publish, and [norms/docs.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/docs.md) for docs. The [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) cover contribution, conduct, AI use, and security. Read the policy a task touches. Report a vulnerability as [SECURITY.md](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/SECURITY.md) says.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include each field the selected form requires. When the form has a Priority field, give one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

# WorldPop R2025A: git-backed Portolan mirror

The tools and the tracked metadata of a Portolan catalog of WorldPop's R2025A
gridded population, built from the WorldPop STAC API
(<https://api.stac.worldpop.org>) and published to Source Cooperative at
`s3://portolan-mirrors/worldpop`, served at
<https://data.source.coop/portolan-mirrors/worldpop/catalog.json>.
Tracking issue: [portolan-data#147](https://github.com/portolan-sdi/portolan-data/issues/147).
Contact: nissim@radiant.earth.

WorldPop's rasters (about 10 TB) are never copied: items link them in place on
data.worldpop.org. The only data this repository publishes are the COG copies
of the 16 global 1 km population mosaics (about 5 GB), three overview COGs,
the item indexes and the metadata.

### Edit the generator, not its output

`tools/build_catalog.py` writes every STAC object under `catalog/`;
`tools/docs.py` writes every README.md, AGENTS.md and style. Product facts
(DOIs, citations, Hub pages) live in `tools/common.py`. Nothing under
`catalog/` is hand-written. The country subcatalogs, item JSON,
`items.parquet`, the overviews and the global COGs are git-ignored: they are
built and published, never committed. Every claim in a published agent guide
is quoted from WorldPop (release statement, Hub, STAC API), from the GHSL Data
Package 2023, or measured by this mirror.

### State

`work/state/state.json.gz` holds every upstream item this catalog uses
(normalized), the size, ETag, Last-Modified and (for the population and
urbanisation products) sha256 of every linked file, the global COGs and the
overviews. It is published at `sync/state.json.gz`.
`tools/build_catalog.py --from-published` rebuilds the whole tree from it.
Never hand-edit it. Its `pending` field lists countries a sync has not
re-harvested yet.

### Sync

`tools/sync.py` (weekly in `.github/workflows/sync.yml`) compares each API
collection's `last_modified` with the state, re-harvests the countries that
changed, checks their files with HEAD, re-hashes changed files within a
budget, re-converts a changed global mosaic, and rebuilds the tree. New
WorldPop releases or products are reported in an issue and never added
automatically. A run that would remove a country, a product-year or a Hub
band (unlisted, or no longer served) stops before anything changes: its log
has ANOMALY lines and a digest, and the failure issue opens. Check it on
WorldPop's side, then run the workflow with `accept_changes` set to that
digest, which applies exactly the listed removals; the documented queries
then run on the rebuilt tree before anything is published. Three cases stop
the run without a digest and need a code change: an item or band listed
twice, a Hub file named for another year, and an API that lists fewer than
90% of the mirrored countries. Be polite to WorldPop's server: it answers 503 under load, so keep
`--workers` at 4 or fewer.

### Publishing

CI publishes: `.github/workflows/sync.yml` and `.github/workflows/publish.yml`
(on every push to main, while that commit is still the tip), both with the
org's OIDC role. To publish by hand from the VM, use the `source-coop-proxy`
AWS profile, whose `credential_process` refreshes the Source Cooperative
credentials during a long upload. `--via-proxy` is what sends the upload to the
data.source.coop gateway. Do not export `source-coop creds` into the shell:
exported keys override the profile and do not refresh, so a long upload fails
when they expire.

```bash
AWS_PROFILE=source-coop-proxy .venv/bin/python tools/publish.py --via-proxy --confirm \
  && AWS_PROFILE=source-coop-proxy .venv/bin/python tools/publish_state.py --via-proxy --confirm
```

`tools/publish.py` runs `tools/preflight.py` first, uploads only changed
files and never deletes. This repository does not use `portolan push`.

### Gates

`python tests/run_all.py` runs the link, publish, index, sync, STAC schema and
rashid gates. `python tests/test_doc_queries.py` runs every documented query
against the publication (CI runs it after each publish and weekly).
