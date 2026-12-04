#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""One command: collect GitHub data, aggregate it, and serve the dashboard.

  python3 devstats.py                          # collect + aggregate + serve on :8000
  python3 devstats.py --no-collect             # reuse cached data/raw, just re-aggregate and serve
  python3 devstats.py --no-serve               # build site/data.json only (used by CI)
  python3 devstats.py --repos nvkr --max-pages 1   # unknown options are passed to collector/collect.py
"""
import argparse
import functools
import http.server
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "collector"))
import aggregate  # noqa: E402
import collect  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-collect", action="store_true", help="skip fetching; use cached data/raw")
    ap.add_argument("--collect-only", action="store_true", help="fetch into data/raw and stop; aggregate later with --no-collect")
    ap.add_argument("--no-serve", action="store_true", help="do not start the local web server")
    ap.add_argument("--port", type=int, default=8000)
    args, collect_args = ap.parse_known_args()

    if not args.no_collect:
        rc = collect.main(["--out", str(ROOT / "data/raw"), *collect_args])
        if rc or args.collect_only:
            return rc
    aggregate.main(["--raw", str(ROOT / "data/raw"), "--config", str(ROOT / "config/affiliations.yml"),
                    "--metrics", str(ROOT / "config/metrics.yml"),
                    "--out", str(ROOT / "site/data.json")])
    shutil.copyfile(ROOT / "config/repos.yml", ROOT / "site/repos.yml")  # the page links to the repo list it was built from
    shutil.copyfile(ROOT / "NOTICES", ROOT / "site/NOTICES.txt")  # and to the notices, so the local page and the published one both have them
    if args.no_serve:
        return 0
    if shutil.which("node"):  # the page links to the summary card
        subprocess.run(["node", str(ROOT / "tools/pulse.js")], cwd=ROOT, check=False)
    else:
        print("node not found: skipping the summary card (site/pulse.svg)", file=sys.stderr)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "site"))
    print(f"serving http://localhost:{args.port}  (Ctrl+C to stop)")
    try:
        http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler).serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
