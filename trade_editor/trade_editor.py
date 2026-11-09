#!/usr/bin/env python3
"""Backward-compatible launcher; the real entry point is main.py."""
from main import main

if __name__ == "__main__":
    raise SystemExit(main())
