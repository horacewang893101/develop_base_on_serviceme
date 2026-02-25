"""Package entry point for: python -m requirements_sync"""

import sys

from .sync import main

if __name__ == "__main__":  # pragma: no cover
    main(sys.argv)
