"""Partikel-Effekte — Explosionen bei zerstörten Gegnern."""

import math
import random

import pygame

import settings


class Particle(pygame.sprite.Sprite):
    """Einzelnes Explosions-Partikel — fliegt weg, verblasst und schrumpft."""

    def __init__(self, x: int, y: int):
        super().__init__()
        self.spawn_time = pygame.time.get_ticks()
        self.initial_size = random.randint(
            settings.PARTICLE_SIZE_MIN, settings.PARTICLE_SIZE_MAX
        )
        self.base_color = random.choice(settings.PARTICLE_COLORS)

        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(
            settings.PARTICLE_SPEED_MIN, settings.PARTICLE_SPEED_MAX
        )
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed

        self._base_image = self._build_base_surface(self.initial_size)
        self.image = self._base_image.copy()
        self.image.set_alpha(255)
        self.rect = self.image.get_rect(center=(x, y))

    def _build_base_surface(self, size: int) -> pygame.Surface:
        size = max(1, size)
        surface = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(
            surface, self.base_color, (size // 2, size // 2), max(1, size // 2)
        )
        return surface

    def update(self) -> None:
        elapsed = pygame.time.get_ticks() - self.spawn_time
        if elapsed >= settings.PARTICLE_LIFETIME_MS:
            self.kill()
            return

        self.rect.x += self.vx
        self.rect.y += self.vy

        progress = elapsed / settings.PARTICLE_LIFETIME_MS
        alpha = max(0, int(255 * (1 - progress)))
        scale = max(0.3, 1 - progress * 0.6)
        size = max(1, int(self.initial_size * scale))

        if size != self._base_image.get_width():
            self._base_image = self._build_base_surface(size)

        self.image = self._base_image.copy()
        self.image.set_alpha(alpha)
        center = self.rect.center
        self.rect = self.image.get_rect(center=center)


def spawn_explosion(
    x: int, y: int, particles: pygame.sprite.Group
) -> list["Particle"]:
    count = random.randint(settings.PARTICLE_COUNT_MIN, settings.PARTICLE_COUNT_MAX)
    created = []
    for _ in range(count):
        particle = Particle(x, y)
        particles.add(particle)
        created.append(particle)
    return created
