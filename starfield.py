"""Sternenhintergrund — zweistufiges Parallax-Scrolling für Tiefenwirkung."""

import random

import pygame

import settings


class Starfield:
    """Scrollende Sterne in zwei Tiefenebenen."""

    def __init__(self):
        self._near_stars = self._create_stars(
            settings.STAR_COUNT,
            (settings.COLOR_WHITE, settings.COLOR_GRAY),
        )
        self._far_stars = self._create_stars(
            settings.STAR_COUNT_FAR,
            ((100, 100, 120), (70, 70, 90)),
        )
        self.near_scroll = 0.0
        self.far_scroll = 0.0

    def _create_stars(
        self, count: int, colors: tuple[tuple[int, int, int], ...]
    ) -> list[tuple[int, int, tuple[int, int, int]]]:
        return [
            (
                random.randint(0, settings.SCREEN_WIDTH - 1),
                random.randint(0, settings.SCREEN_HEIGHT - 1),
                random.choice(colors),
            )
            for _ in range(count)
        ]

    def _scroll_layer(
        self,
        stars: list[tuple[int, int, tuple[int, int, int]]],
        scroll: float,
        speed: float,
    ) -> tuple[list[tuple[int, int, tuple[int, int, int]]], float]:
        scroll += speed
        if scroll >= 1.0:
            scroll -= 1.0
            stars = [
                (x, (y + 1) % settings.SCREEN_HEIGHT, color)
                for x, y, color in stars
            ]
        return stars, scroll

    def update(self) -> None:
        """Beide Sternebenen mit unterschiedlicher Geschwindigkeit scrollen."""
        self._far_stars, self.far_scroll = self._scroll_layer(
            self._far_stars, self.far_scroll, settings.STAR_SCROLL_SPEED_FAR
        )
        self._near_stars, self.near_scroll = self._scroll_layer(
            self._near_stars, self.near_scroll, settings.STAR_SCROLL_SPEED
        )

    def _draw_layer(
        self,
        surface: pygame.Surface,
        stars: list[tuple[int, int, tuple[int, int, int]]],
        offset: float,
    ) -> None:
        pixel_offset = int(offset)
        for x, y, color in stars:
            draw_y = (y + pixel_offset) % settings.SCREEN_HEIGHT
            surface.set_at((x, draw_y), color)

    def draw(self, surface: pygame.Surface) -> None:
        """Sterne auf die Oberfläche zeichnen — ferne Ebene zuerst."""
        self._draw_layer(surface, self._far_stars, self.far_scroll)
        self._draw_layer(surface, self._near_stars, self.near_scroll)
