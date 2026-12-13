import os
import sys

# -I keeps this directory off sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Compiled modules go to Alfred's cache, never into the workflow folder.
cache = os.environ.get("alfred_workflow_cache")
if cache:
    sys.pycache_prefix = os.path.join(cache, "pycache")
else:
    sys.dont_write_bytecode = True

from qudwiki.cli import main  # noqa: E402

raise SystemExit(main(sys.argv))
