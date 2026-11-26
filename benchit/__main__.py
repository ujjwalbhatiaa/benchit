"""Run benchit as a module: python -m benchit -n 5 -- true."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
