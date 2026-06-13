"""Sound-Effekte — lädt OGG-Dateien mit Fallback (stumm, wenn Datei fehlt)."""

from pathlib import Path

import pygame

import settings

BONUS_DIR = Path(__file__).resolve().parent / "graphics" / "Bonus"


def _load_sound(filename: str) -> pygame.mixer.Sound | None:
    """Einzelnen Sound laden; None bei Fehler."""
    path = BONUS_DIR / filename
    try:
        if path.exists():
            return pygame.mixer.Sound(str(path))
    except (pygame.error, FileNotFoundError, OSError):
        pass
    return None


class Audio:
    """Zentrale Sound-Verwaltung."""

    _initialized = False
    shoot: pygame.mixer.Sound | None
    explosion: pygame.mixer.Sound | None
    powerup: pygame.mixer.Sound | None
    shield: pygame.mixer.Sound | None
    bomb: pygame.mixer.Sound | None
    hurt: pygame.mixer.Sound | None
    game_over: pygame.mixer.Sound | None
    wave: pygame.mixer.Sound | None

    @classmethod
    def init(cls) -> None:
        if cls._initialized:
            return
        pygame.mixer.init()
        cls.shoot = _load_sound("sfx_laser1.ogg")
        cls.explosion = _load_sound("sfx_zap.ogg")
        cls.powerup = _load_sound("sfx_twoTone.ogg")
        cls.shield = _load_sound("sfx_shieldUp.ogg")
        cls.bomb = _load_sound("sfx_zap.ogg")
        cls.hurt = _load_sound("sfx_shieldDown.ogg")
        cls.game_over = _load_sound("sfx_lose.ogg")
        cls.wave = _load_sound("sfx_shieldUp.ogg")
        cls._initialized = True

    @classmethod
    def _play(cls, sound: pygame.mixer.Sound | None, volume: float) -> None:
        if sound is None or not settings.SOUND_ENABLED:
            return
        sound.set_volume(volume)
        sound.play()

    @classmethod
    def play_shoot(cls) -> None:
        cls._play(cls.shoot, settings.SOUND_VOLUME_SHOOT)

    @classmethod
    def play_explosion(cls) -> None:
        cls._play(cls.explosion, settings.SOUND_VOLUME_EXPLOSION)

    @classmethod
    def play_powerup(cls) -> None:
        cls._play(cls.powerup, settings.SOUND_VOLUME_POWERUP)

    @classmethod
    def play_shield(cls) -> None:
        cls._play(cls.shield, settings.SOUND_VOLUME_POWERUP)

    @classmethod
    def play_bomb(cls) -> None:
        cls._play(cls.bomb, settings.SOUND_VOLUME_BOMB)

    @classmethod
    def play_hurt(cls) -> None:
        cls._play(cls.hurt, settings.SOUND_VOLUME_HURT)

    @classmethod
    def play_game_over(cls) -> None:
        cls._play(cls.game_over, settings.SOUND_VOLUME_GAME_OVER)

    @classmethod
    def play_wave(cls) -> None:
        cls._play(cls.wave, settings.SOUND_VOLUME_WAVE)
