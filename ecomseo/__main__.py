"""Entry point: `python -m ecomseo audit --sitemap https://example.com/sitemap.xml`."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
