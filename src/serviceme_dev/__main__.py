"""Package entry point: python -m serviceme_dev"""
import sys

from .sync import main

if __name__ == "__main__":  # pragma: no cover
    main(sys.argv)
