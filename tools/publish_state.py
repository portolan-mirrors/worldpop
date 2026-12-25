#!/usr/bin/env python3
"""Upload the sync state the published catalog was built from.

Writes work/state/state.json.gz to <write_prefix>/sync/state.json.gz, beside
the catalog. tools/sync.py compares the next STAC API reading with it, and
tools/build_catalog.py --from-published rebuilds the tree from it. Run it only
after tools/publish.py --confirm succeeded: the state must never get ahead of
the published catalog, or the next sync would see no change and skip a
republish. It refuses a state with countries still pending.

    .venv/bin/python tools/publish_state.py [--via-proxy] --confirm
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish  # noqa: E402
from common import STATE_FILE, load_state  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--confirm", action="store_true", help="actually upload")
    parser.add_argument("--via-proxy", action="store_true",
                        help="write through data.source.coop (see publish.py)")
    args = parser.parse_args()
    if not STATE_FILE.exists():
        sys.exit(f"missing {STATE_FILE}; run tools/sync.py first")
    state = load_state()
    if state.get("pending"):
        sys.exit(f"{len(state['pending'])} countries still pending; finish the sync first")
    if state.get("build") != "complete":
        sys.exit("the state is from a sync that did not finish building; rerun tools/sync.py")
    if not state.get("synced"):
        sys.exit("the state has no sync time")
    config = publish.load_config()
    if args.via_proxy:
        config = publish.via_proxy(config)
    bucket, prefix = publish.split_s3_uri(config["write_prefix"])
    key = f"{prefix}/sync/state.json.gz"
    print(f"  {'upload' if args.confirm else 'would upload'}  s3://{bucket}/{key}")
    if not args.confirm:
        print("dry run. re-run with --confirm to upload.")
        return 0
    client = publish.s3_client(publish.aws_session(config), config)
    client.upload_file(str(STATE_FILE), bucket, key,
                       ExtraArgs={"ContentType": "application/gzip"})
    print("uploaded the state")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
