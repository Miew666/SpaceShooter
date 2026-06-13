"""Persistenter Highscore — einfache Datei im Projektordner."""

from pathlib import Path

HIGHSCORE_FILE = Path(__file__).resolve().parent / "highscore.txt"


def load_highscore() -> int:
    """Gespeicherten Highscore lesen."""
    try:
        if HIGHSCORE_FILE.exists():
            return max(0, int(HIGHSCORE_FILE.read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        pass
    return 0


def save_highscore(score: int) -> int:
    """Highscore speichern, wenn neuer Rekord. Gibt aktuellen Rekord zurück."""
    current = load_highscore()
    if score > current:
        HIGHSCORE_FILE.write_text(str(score), encoding="utf-8")
        return score
    return current
