"""Partikel-Effekte — Explosionen, Triebwerks-Trail und Treffer-Funken."""

import math
import random

import pygame

import settings


class Particle(pygame.sprite.Sprite):
    """Einzelnes Explosions-Partikel — fliegt weg, verblasst und schrumpft."""

    def __init__(
        self,
        x: int,
        y: int,
        colors: list[tuple[int, int, int]] | None = None,
        lifetime_ms: int | None = None,
        size_range: tuple[int, int] | None = None,
        speed_range: tuple[float, float] | None = None,
    ):
        super().__init__()
        self.spawn_time = pygame.time.get_ticks()
        self.lifetime_ms = lifetime_ms or settings.PARTICLE_LIFETIME_MS
        size_min, size_max = size_range or (
            settings.PARTICLE_SIZE_MIN,
            settings.PARTICLE_SIZE_MAX,
        )
        self.initial_size = random.randint(size_min, size_max)
        palette = colors or settings.PARTICLE_COLORS
        self.base_color = random.choice(palette)

        speed_min, speed_max = speed_range or (
            settings.PARTICLE_SPEED_MIN,
            settings.PARTICLE_SPEED_MAX,
        )
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(speed_min, speed_max)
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
        if elapsed >= self.lifetime_ms:
            self.kill()
            return

        self.rect.x += self.vx
        self.rect.y += self.vy

        progress = elapsed / self.lifetime_ms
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
) -> list[Particle]:
    count = random.randint(settings.PARTICLE_COUNT_MIN, settings.PARTICLE_COUNT_MAX)
    created = []
    for _ in range(count):
        particle = Particle(x, y)
        particles.add(particle)
        created.append(particle)
    return created


def spawn_hit_spark(x: int, y: int, particles: pygame.sprite.Group) -> None:
    """Kleine Funken bei Treffer ohne Zerstörung."""
    for _ in range(4):
        particle = Particle(
            x + random.randint(-6, 6),
            y + random.randint(-6, 6),
            colors=settings.HIT_SPARK_COLORS,
            lifetime_ms=220,
            size_range=(2, 4),
            speed_range=(1.0, 3.0),
        )
        particles.add(particle)


def spawn_engine_trail(x: int, y: int, particles: pygame.sprite.Group) -> None:
    """Kurzer blauer Triebwerks-Schweif hinter dem Spieler."""
    particle = Particle(
        x + random.randint(-5, 5),
        y + random.randint(0, 4),
        colors=settings.ENGINE_TRAIL_COLORS,
        lifetime_ms=280,
        size_range=(2, 5),
        speed_range=(0.8, 2.5),
    )
    particle.vy = abs(particle.vy)
    particles.add(particle)


def spawn_pickup_spark(
    x: int, y: int, particles: pygame.sprite.Group, powerup_type: str
) -> None:
    """Funken beim Einsammeln eines Power-Ups."""
    colors = settings.POWERUP_PICKUP_COLORS.get(
        powerup_type, settings.POWERUP_PICKUP_COLORS["laser"]
    )
    for _ in range(6):
        particle = Particle(
            x + random.randint(-10, 10),
            y + random.randint(-10, 10),
            colors=colors,
            lifetime_ms=350,
            size_range=(3, 6),
            speed_range=(1.5, 4.0),
        )
        particles.add(particle)
