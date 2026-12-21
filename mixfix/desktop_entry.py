"""Entry point for PyInstaller standalone desktop executable."""

import sys
from mixfix.__main__ import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.extend(["serve", "--window"])
    main()
