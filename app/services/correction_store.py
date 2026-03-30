"""
CorrectionStore — Self-learning OCR corrections.

Saves user corrections to a JSON file. When OCR produces garbled text,
the system checks this store first before fuzzy matching.

Flow:
1. OCR extracts "NET MONGOL"
2. CorrectionStore checks: we've seen this before? → Yes → return "NEI MONGOL"
3. If not found, fuzzy_match_place() runs
4. When user edits the form, save the correction for next time
"""
from __future__ import annotations

import json
import os
from typing import Optional


class CorrectionStore:
    """Persistent store for OCR text corrections."""

    _instance: Optional[CorrectionStore] = None

    def __init__(self, store_path: str = ""):
        if not store_path:
            # Default: data/ alongside the exe (or project root in dev)
            import sys
            if getattr(sys, 'frozen', False):
                # PyInstaller bundle: use exe directory (writable)
                app_dir = os.path.dirname(sys.executable)
            else:
                app_dir = os.path.dirname(os.path.dirname(os.path.dirname(
                    os.path.abspath(__file__)
                )))
            data_dir = os.path.join(app_dir, "data")
            os.makedirs(data_dir, exist_ok=True)
            store_path = os.path.join(data_dir, "ocr_corrections.json")

        self._path = store_path
        self._corrections: dict[str, str] = {}
        self._load()

    @classmethod
    def get_instance(cls) -> CorrectionStore:
        """Singleton access."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _load(self):
        """Load corrections from disk."""
        if os.path.exists(self._path):
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._corrections = data.get("place_corrections", {})
                    print(f"[CorrectionStore] Loaded {len(self._corrections)} corrections from {self._path}")
            except (json.JSONDecodeError, KeyError):
                self._corrections = {}

    def _save(self):
        """Persist corrections to disk."""
        try:
            data = {
                "place_corrections": self._corrections,
            }
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            print(f"[CorrectionStore] Save error: {e}")

    def lookup(self, ocr_text: str) -> Optional[str]:
        """
        Check if we have a correction for this OCR text.
        Returns the corrected text or None.
        """
        key = ocr_text.strip().upper()
        return self._corrections.get(key)

    def learn(self, ocr_text: str, corrected_text: str):
        """
        Save a correction: ocr_text → corrected_text.
        Only saves if the texts are different and non-empty.
        """
        if not ocr_text or not corrected_text:
            return

        key = ocr_text.strip().upper()
        value = corrected_text.strip()

        # Don't save if they're the same
        if key == value.upper():
            return

        self._corrections[key] = value
        self._save()
        print(f"[CorrectionStore] Learned: '{ocr_text}' → '{corrected_text}'")

    def get_all(self) -> dict[str, str]:
        """Return all corrections."""
        return dict(self._corrections)

    def remove(self, ocr_text: str):
        """Remove a correction."""
        key = ocr_text.strip().upper()
        if key in self._corrections:
            del self._corrections[key]
            self._save()
