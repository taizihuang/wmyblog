"""Allow ``python -m wmyblog``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
