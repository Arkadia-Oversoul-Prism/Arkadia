"""Isolated runtime worker for Arkadia's bounded READ/LIST execution.

The worker is a subordinate executor. It holds no canonical project database,
identity provider, authorization store, or evidence store. It accepts only a
signed request from the canonical Render API, materializes a disposable
snapshot, performs the requested READ/LIST operations, and returns signed
observations for the API to record.
"""
from __future__ import annotations

__all__ = ["__version__"]

__version__ = "1.0.0"
