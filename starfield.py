"""Sternenhintergrund — langsam scrollende Parallax-Sterne."""

import random

import pygame

import settings


class Starfield:
    """Scrollende Sterne für mehr Tiefenwirkung."""

    def __init__(self):
        self._stars = [
            (
                random.randint(0, settings.SCREEN_WIDTH - 1),
                random.randint(0, settings.SCREEN_HEIGHT - 1),
                random.choice([settings.COLOR_WHITE, settings.COLOR_GRAY]),
            )
            for _ in range(settings.STAR_COUNT)
        ]
        self.scroll_y = 0.0

    def update(self) -> None:
        """Sterne langsam nach unten scrollen."""
        self.scroll_y += settings.STAR_SCROLL_SPEED
        if self.scroll_y >= 1.0:
            self.scroll_y -= 1.0
            self._stars = [
                (x, (y + 1) % settings.SCREEN_HEIGHT, color)
                for x, y, color in self._stars
            ]

    def draw(self, surface: pygame.Surface) -> None:
        """Sterne auf die Oberfläche zeichnen."""
        offset = int(self.scroll_y)
        for x, y, color in self._stars:
            draw_y = (y + offset) % settings.SCREEN_HEIGHT
            surface.set_at((x, draw_y), color)
