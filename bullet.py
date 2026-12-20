"""Spieler-Projektil — verschiedene Waffentypen mit eigenem Verhalten."""

import math

import pygame

import settings
from assets import Assets


class Bullet(pygame.sprite.Sprite):
    """Projektil des Spielers — Bewegung geradeaus, Homing oder Pierce."""

    @classmethod
    def weak(cls, x: int, y: int) -> "Bullet":
        """Kleiner, schwächerer Laser für Drohnen."""
        return cls(x, y, kind="weak")

    @classmethod
    def standard(cls, x: int, y: int, angle_deg: float = 0) -> "Bullet":
        """Standard-Blaster-Schuss."""
        return cls(x, y, angle_deg=angle_deg, kind="standard")

    @classmethod
    def spread(cls, x: int, y: int, angle_deg: float) -> "Bullet":
        """Leichter Streuschuss — etwas langsamer."""
        return cls(x, y, angle_deg=angle_deg, kind="spread")

    @classmethod
    def beam(cls, x: int, y: int) -> "Bullet":
        """Schneller Doppelstrahl."""
        return cls(x, y, kind="beam")

    @classmethod
    def pulse(cls, x: int, y: int, angle_deg: float = 0) -> "Bullet":
        """Schwerer Impuls — doppelter Schaden."""
        return cls(x, y, angle_deg=angle_deg, kind="pulse")

    @classmethod
    def missile(cls, x: int, y: int, angle_deg: float = 0) -> "Bullet":
        """Langsame Rakete mit leichter Zielsuchung."""
        return cls(x, y, angle_deg=angle_deg, kind="missile")

    @classmethod
    def plasma_beam(cls, x: int, y: int, wide: bool = False) -> "Bullet":
        """Plasmastrahl — durchdringt Gegner."""
        return cls(x, y, kind="plasma", wide=wide)

    def __init__(
        self,
        x: int,
        y: int,
        angle_deg: float = 0,
        kind: str = "standard",
        wide: bool = False,
    ):
        super().__init__()
        self.kind = kind
        self.plasma = kind == "plasma"
        self.weak = kind == "weak"
        self.homing = kind == "missile"
        self.pierce = kind == "plasma"
        self.wide = wide
        self.damage = 1

        if self.weak:
            speed = settings.DRONE_BULLET_SPEED
            self.vx = 0.0
            self.vy = -speed
            self.max_speed = speed
            self.homing_strength = 0.0
            self.image = Assets.drone_laser.copy()
            self.rect = self.image.get_rect(midbottom=(x, y))
            self.glow_color = settings.COLOR_BULLET
            return

        if kind == "spread":
            speed = settings.SPREAD_BULLET_SPEED
            self.damage = 1
        elif kind == "beam":
            speed = settings.BEAM_BULLET_SPEED
            angle_deg = 0
        elif kind == "pulse":
            speed = settings.PULSE_BULLET_SPEED
            self.damage = settings.PULSE_BULLET_DAMAGE
        elif kind == "missile":
            speed = settings.MISSILE_BULLET_SPEED
            self.damage = settings.MISSILE_BULLET_DAMAGE
            self.homing_strength = settings.MISSILE_HOMING_STRENGTH
            self.max_speed = settings.MISSILE_MAX_SPEED
        elif kind == "plasma":
            speed = settings.PLASMA_SPEED
            self.pierce = True
            self.damage = settings.PLASMA_BULLET_DAMAGE if wide else 1
        else:
            speed = settings.BULLET_SPEED

        if kind != "missile":
            self.max_speed = speed
            self.homing_strength = 0.0

        rad = math.radians(angle_deg)
        self.vx = speed * math.sin(rad)
        self.vy = -speed * math.cos(rad)

        self.image = self._build_image(kind, wide, angle_deg, self.vx, self.vy)
        self.rect = self.image.get_rect(midbottom=(x, y))
        self.glow_color = self._glow_for_kind(kind)

    def _build_image(
        self,
        kind: str,
        wide: bool,
        angle_deg: float,
        vx: float,
        vy: float,
    ) -> pygame.Surface:
        if kind == "plasma":
            return Assets.player_plasma_wide.copy() if wide else Assets.player_plasma.copy()
        if kind == "pulse":
            return Assets.player_pulse.copy()
        if kind == "missile":
            return Assets.player_missile.copy()
        if kind == "beam":
            return Assets.player_beam.copy()
        if kind == "spread":
            if angle_deg == 0:
                return Assets.player_spread.copy()
            return Assets.rotated_spread(self.vx, self.vy)
        if angle_deg == 0:
            return Assets.player_laser.copy()
        return Assets.rotated_player_laser(vx, vy)

    def _glow_for_kind(self, kind: str) -> tuple[int, int, int]:
        glow_map = {
            "plasma": settings.COLOR_PLASMA,
            "pulse": settings.COLOR_PULSE,
            "missile": settings.COLOR_BOMB,
            "beam": settings.COLOR_PLAYER,
            "spread": (255, 220, 80),
            "standard": settings.COLOR_BULLET,
        }
        return glow_map.get(kind, settings.COLOR_WHITE)

    def update(self, enemies: pygame.sprite.Group | None = None) -> None:
        """Projektil bewegen; Raketen zielen leicht auf nahe Gegner."""
        if self.homing and enemies is not None:
            self._apply_homing(enemies)

        self.rect.x += self.vx
        self.rect.y += self.vy
        if (
            self.rect.bottom < 0
            or self.rect.right < 0
            or self.rect.left > settings.SCREEN_WIDTH
            or self.rect.top > settings.SCREEN_HEIGHT
        ):
            self.kill()

    def _apply_homing(self, enemies: pygame.sprite.Group) -> None:
        nearest = None
        best_dist = settings.MISSILE_HOMING_RANGE ** 2
        for enemy in enemies:
            if enemy.rect.centery >= self.rect.centery:
                continue
            dx = enemy.rect.centerx - self.rect.centerx
            dy = enemy.rect.centery - self.rect.centery
            dist_sq = dx * dx + dy * dy
            if dist_sq < best_dist:
                best_dist = dist_sq
                nearest = enemy

        if nearest is None:
            return

        dx = nearest.rect.centerx - self.rect.centerx
        dy = nearest.rect.centery - self.rect.centery
        dist = max(1.0, math.hypot(dx, dy))
        self.vx += (dx / dist) * self.homing_strength
        self.vy += (dy / dist) * self.homing_strength
        speed = math.hypot(self.vx, self.vy)
        if speed > self.max_speed:
            self.vx = self.vx / speed * self.max_speed
            self.vy = self.vy / speed * self.max_speed
