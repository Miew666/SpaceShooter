"""Schwebende Punkte-Anzeige — kurzer Text steigt nach Treffern auf."""

import pygame

import settings


class FloatingScore(pygame.sprite.Sprite):
    """Kleiner Score-Text, der nach oben driftet und verblasst."""

    LIFETIME_MS = 800

    def __init__(
        self,
        x: int,
        y: int,
        text: str,
        color: tuple[int, int, int] = settings.COLOR_WHITE,
    ):
        super().__init__()
        self.spawn_time = pygame.time.get_ticks()
        font = pygame.font.SysFont(None, 24)
        self._base_image = font.render(text, True, color)
        self.image = self._base_image.copy()
        self.rect = self.image.get_rect(center=(x, y))
        self.vy = -1.2

    def update(self) -> None:
        elapsed = pygame.time.get_ticks() - self.spawn_time
        if elapsed >= self.LIFETIME_MS:
            self.kill()
            return

        self.rect.y += self.vy
        alpha = max(0, 255 - int(elapsed * 0.35))
        self.image = self._base_image.copy()
        self.image.set_alpha(alpha)
