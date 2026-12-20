"""Persistenter Highscore und Best-Welle — einfache Datei im Projektordner."""

from pathlib import Path

HIGHSCORE_FILE = Path(__file__).resolve().parent / "highscore.txt"


def load_stats() -> tuple[int, int]:
    """Score-Rekord und höchste Welle lesen."""
    try:
        if HIGHSCORE_FILE.exists():
            raw = HIGHSCORE_FILE.read_text(encoding="utf-8").strip()
            if "," in raw:
                score_str, wave_str = raw.split(",", 1)
                return max(0, int(score_str)), max(0, int(wave_str))
            return max(0, int(raw)), 0
    except (OSError, ValueError):
        pass
    return 0, 0


def load_highscore() -> int:
    """Gespeicherten Highscore lesen."""
    return load_stats()[0]


def save_highscore(score: int, wave: int = 0) -> tuple[int, int]:
    """Rekorde speichern. Gibt aktuellen Score-Rekord und Best-Welle zurück."""
    best_score, best_wave = load_stats()
    if score > best_score:
        best_score = score
    if wave > best_wave:
        best_wave = wave
    try:
        HIGHSCORE_FILE.write_text(f"{best_score},{best_wave}", encoding="utf-8")
    except OSError:
        pass  # Spiel läuft auch ohne beschreibbaren Speicher weiter
    return best_score, best_wave
