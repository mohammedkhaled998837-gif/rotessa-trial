"""Run the tool as a module, the same way the console script runs it.

``python -m rotessa`` and the installed ``rotessa`` command share this entry
point, so a difference between them is a defect rather than a preference. It
exists because a tool that can only be reached through its installed script
cannot be run from a checkout, and the exit status is the contract either way.
"""

from __future__ import annotations

import sys

from rotessa.cli.main import main

if __name__ == "__main__":
    sys.exit(main())
