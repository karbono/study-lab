"""Entry point for `python3 -m providers`."""
import sys

from .labs import main

if __name__ == "__main__":
    sys.exit(main())
