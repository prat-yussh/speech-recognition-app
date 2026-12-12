"""Utility layer: small helpers for saving transcripts."""

from datetime import datetime


def default_filename():
    """Suggested file name, e.g. transcript_2026-12-11_21-30.txt"""
    return datetime.now().strftime("transcript_%Y-%m-%d_%H-%M.txt")


def save_text(path, text):
    """Write the transcript to a UTF-8 text file (UTF-8 keeps Hindi etc. intact)."""
    with open(path, "w", encoding="utf-8") as file:
        file.write(text)
