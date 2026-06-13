"""Gegnerische Raumschiffe — Basisklasse und drei spezialisierte Typen."""

import random

import pygame

import settings
from assets import Assets
from enemy_projectile import GruntLaser, ScatterOrb, SniperBeam


class Enemy(pygame.sprite.Sprite):
    """Basisklasse für alle Gegner — Bewegung, Respawn und Schuss-Cooldown."""

    score_value = settings.SCORE_PER_HIT
    shoot_interval_ms: int = 2000
    shoot_jitter_ms: int = 0
    telegraph_ms: int = 0

    def __init__(
        self,
        x: int,
        y: int,
        ship_sprite: pygame.Surface,
        speed: float | None = None,
    ):
        super().__init__()
        self.image = ship_sprite.copy()
        self.rect = self.image.get_rect(topleft=(x, y))
        self.speed = settings.ENEMY_SPEED if speed is None else speed
        self.shoot_interval = self.shoot_interval_ms
        self.hp = 1
        self.max_hp = 1
        self.is_elite = False
        self._hit_flash_until = 0
        self._next_shot_at = pygame.time.get_ticks() + self._random_shoot_delay()

    def _random_shoot_delay(self) -> int:
        """Schuss-Intervall mit optionalem Zufalls-Jitter."""
        jitter = random.randint(-self.shoot_jitter_ms, self.shoot_jitter_ms)
        return max(500, self.shoot_interval + jitter)

    @classmethod
    def spawn_at_top(
        cls, speed: float | None = None, x: int | None = None, y: int | None = None
    ) -> "Enemy":
        """Neuen Gegner am oberen Bildschirmrand erzeugen."""
        if x is None:
            x = random.randint(0, settings.SCREEN_WIDTH - settings.ENEMY_WIDTH)
        if y is None:
            y = -settings.ENEMY_HEIGHT
        return cls(x, y, speed=speed)

    def make_elite(self) -> None:
        """Gegner als Elite markieren — doppelte HP und Punkte."""
        if self.is_elite:
            return
        self.is_elite = True
        self.hp = settings.ELITE_HP
        self.max_hp = settings.ELITE_HP
        self.score_value = int(self.score_value * settings.ELITE_SCORE_MULTIPLIER)
        tint = pygame.Surface(self.image.get_size(), pygame.SRCALPHA)
        tint.fill((*settings.COLOR_MAGNET, 70))
        self.image.blit(tint, (0, 0))

    def take_damage(self, amount: int = 1) -> bool:
        """Schaden zufügen. True, wenn der Gegner zerstört wird."""
        self.hp -= amount
        self._hit_flash_until = pygame.time.get_ticks() + 90
        return self.hp <= 0

    def is_telegraphing(self) -> bool:
        """True kurz vor dem nächsten Schuss — für Warn-Anzeige."""
        if self.telegraph_ms <= 0:
            return False
        remaining = self._next_shot_at - pygame.time.get_ticks()
        return 0 < remaining <= self.telegraph_ms

    def _create_projectiles(self, player: pygame.sprite.Sprite) -> list:
        """Projektile erzeugen — in Unterklassen implementieren."""
        raise NotImplementedError

    def try_shoot(
        self, enemy_lasers: pygame.sprite.Group, player: pygame.sprite.Sprite
    ) -> list:
        """Schießen, wenn Cooldown abgelaufen; Projektile zur Group hinzufügen."""
        now = pygame.time.get_ticks()
        if now < self._next_shot_at:
            return []

        projectiles = self._create_projectiles(player)
        for projectile in projectiles:
            enemy_lasers.add(projectile)
        self._next_shot_at = now + self._random_shoot_delay()
        return projectiles

    def update(self) -> None:
        """Gegner nach unten bewegen; am unteren Rand entfernen."""
        self.rect.y += self.speed
        if self.rect.top > settings.SCREEN_HEIGHT:
            self.kill()


class GruntEnemy(Enemy):
    """Standard-Gegner — schießt rote Laser gerade nach unten."""

    score_value = settings.SCORE_PER_HIT

    shoot_interval_ms = settings.GRUNT_SHOOT_MS
    shoot_jitter_ms = 200

    def __init__(self, x: int, y: int, speed: float | None = None):
        super().__init__(x, y, Assets.enemy_grunt, speed=speed)

    def _create_projectiles(self, player: pygame.sprite.Sprite) -> list:
        laser = GruntLaser.from_enemy(self.rect.centerx, self.rect.bottom)
        return [laser]


class SniperEnemy(Enemy):
    """Gezielter Jäger — schießt selten, aber schnell auf den Spieler."""

    score_value = settings.SNIPER_SCORE_PER_HIT

    shoot_interval_ms = settings.SNIPER_SHOOT_MS
    shoot_jitter_ms = 300
    telegraph_ms = settings.SNIPER_TELEGRAPH_MS

    def __init__(self, x: int, y: int, speed: float | None = None):
        super().__init__(x, y, Assets.enemy_sniper, speed=speed)

    def _create_projectiles(self, player: pygame.sprite.Sprite) -> list:
        beam = SniperBeam.toward_player(
            self.rect.centerx,
            self.rect.bottom,
            player.rect.centerx,
            player.rect.centery,
        )
        return [beam]


class ScatterEnemy(Enemy):
    """Sperrfeuer-Schiff — feuert 3 Kugeln im Fächer ab."""

    score_value = settings.SCATTER_SCORE_PER_HIT

    shoot_interval_ms = settings.SCATTER_SHOOT_MS
    shoot_jitter_ms = 400
    telegraph_ms = settings.SCATTER_TELEGRAPH_MS

    def __init__(self, x: int, y: int, speed: float | None = None):
        super().__init__(x, y, Assets.enemy_scatter, speed=speed)

    def _create_projectiles(self, player: pygame.sprite.Sprite) -> list:
        origin_x = self.rect.centerx
        origin_y = self.rect.bottom
        angles = (
            -settings.SCATTER_FAN_ANGLE,
            0,
            settings.SCATTER_FAN_ANGLE,
        )
        return [ScatterOrb.with_angle(origin_x, origin_y, angle) for angle in angles]


class BossEnemy(Enemy):
    """Schwerer Boss — alle 10 Wellen, viel HP, Doppelschuss."""

    score_value = settings.BOSS_SCORE
    shoot_interval_ms = settings.BOSS_SHOOT_MS
    shoot_jitter_ms = 150

    def __init__(self, x: int, y: int, speed: float | None = None):
        boss_sprite = pygame.transform.scale(
            Assets.enemy_scatter,
            (settings.BOSS_WIDTH, settings.BOSS_HEIGHT),
        )
        super().__init__(x, y, boss_sprite, speed=speed or settings.BOSS_SPEED)
        self.is_boss = True
        self.is_elite = False
        self.hp = settings.BOSS_HP
        self.max_hp = settings.BOSS_HP
        tint = pygame.Surface(self.image.get_size(), pygame.SRCALPHA)
        tint.fill((*settings.COLOR_BOSS, 90))
        self.image.blit(tint, (0, 0))

    def _create_projectiles(self, player: pygame.sprite.Sprite) -> list:
        origin_y = self.rect.bottom
        offset = self.rect.width // 4
        left = GruntLaser.from_enemy(self.rect.centerx - offset, origin_y)
        right = GruntLaser.from_enemy(self.rect.centerx + offset, origin_y)
        return [left, right]


ENEMY_TYPES = [GruntEnemy, SniperEnemy, ScatterEnemy]
