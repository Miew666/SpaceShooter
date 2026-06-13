"""Spieler-Raumschiff."""

import math

import pygame

import settings
from assets import Assets
from bullet import Bullet
from drone import Drone


class Player(pygame.sprite.Sprite):
    """Steuerbares Raumschiff am unteren Bildschirmrand."""

    def __init__(self):
        super().__init__()
        self.image = Assets.player_ship.copy()
        self.rect = self.image.get_rect(
            midbottom=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT - 20)
        )
        self.laser_level = 1
        self.drones: list[Drone] = []
        self.shield_active = False
        self.magnet_active_until = 0
        self._last_shot = 0
        self.invincible_until = 0
        self._blink_visible = True
        self._blink_timer = 0
        self._tilt_angle = 0.0

    @property
    def is_invincible(self) -> bool:
        """True, wenn der Spieler gerade unverwundbar ist."""
        return pygame.time.get_ticks() < self.invincible_until

    def make_invincible(self, duration_ms: int | None = None) -> None:
        """Kurze Unverwundbarkeit nach Treffer aktivieren."""
        ms = duration_ms if duration_ms is not None else settings.INVINCIBILITY_MS
        self.invincible_until = pygame.time.get_ticks() + ms

    @property
    def magnet_active(self) -> bool:
        """True, solange der Magnet-Modus läuft."""
        return pygame.time.get_ticks() < self.magnet_active_until

    def activate_shield(self) -> bool:
        """Schutzschild aktivieren. False, wenn bereits aktiv."""
        if self.shield_active:
            return False
        self.shield_active = True
        return True

    def activate_magnet(self) -> None:
        """Magnet-Modus aktivieren — Timer wird bei erneutem Pickup erneuert."""
        self.magnet_active_until = (
            pygame.time.get_ticks() + settings.MAGNET_DURATION_MS
        )

    def upgrade_laser(self) -> bool:
        """Laser-Stufe um 1 erhöhen. False, wenn bereits Maximum."""
        if self.laser_level >= settings.MAX_LASER_LEVEL:
            return False
        self.laser_level += 1
        return True

    def downgrade_laser(self) -> None:
        """Laser-Stufe um 1 senken (minimal Stufe 1)."""
        self.laser_level = max(1, self.laser_level - 1)

    def add_drone(self) -> Drone | None:
        """Neue Drohne spawnen, bis maximal zwei Begleiter."""
        if len(self.drones) >= settings.MAX_DRONES:
            return None
        drone = Drone(self, len(self.drones))
        self.drones.append(drone)
        return drone

    def update_drones(self) -> None:
        """Alle aktiven Drohnen der Spielerbewegung folgen lassen."""
        for drone in self.drones:
            drone.update()

    def _get_shoot_cooldown(self) -> int:
        """Feuerrate abhängig von der Laser-Stufe."""
        if self.laser_level >= 5:
            return settings.BULLET_COOLDOWN_L5
        if self.laser_level >= 4:
            return settings.BULLET_COOLDOWN_L4
        return settings.BULLET_COOLDOWN

    def _create_bullets_for_level(self) -> list[Bullet]:
        """Projektile gemäß aktueller Laser-Stufe erzeugen."""
        cx = self.rect.centerx
        top = self.rect.top

        if self.laser_level == 1:
            return [Bullet(cx, top)]

        if self.laser_level == 2:
            offset = settings.DUAL_SHOT_OFFSET
            return [Bullet(cx - offset, top), Bullet(cx + offset, top)]

        if self.laser_level in (3, 4):
            angles = (
                -settings.FAN_ANGLE_L3,
                0,
                settings.FAN_ANGLE_L3,
            )
            return [Bullet.with_angle(cx, top, angle) for angle in angles]

        # Stufe 5: breiter Plasmastrahl
        return [Bullet.plasma_beam(cx, top)]

    def update(self, keys: pygame.key.ScancodeWrapper) -> None:
        """Bewegung per Pfeiltasten oder WASD; Position an Bildschirmränder clampen."""
        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        up = keys[pygame.K_UP] or keys[pygame.K_w]
        down = keys[pygame.K_DOWN] or keys[pygame.K_s]

        if left:
            self.rect.x -= settings.PLAYER_SPEED
        if right:
            self.rect.x += settings.PLAYER_SPEED
        if up:
            self.rect.y -= settings.PLAYER_SPEED
        if down:
            self.rect.y += settings.PLAYER_SPEED

        if left and not right:
            self._tilt_angle = max(-15.0, self._tilt_angle - 1.5)
        elif right and not left:
            self._tilt_angle = min(15.0, self._tilt_angle + 1.5)
        else:
            self._tilt_angle *= 0.85
            if abs(self._tilt_angle) < 0.3:
                self._tilt_angle = 0.0

        self.rect.left = max(0, self.rect.left)
        self.rect.right = min(settings.SCREEN_WIDTH, self.rect.right)
        self.rect.top = max(0, self.rect.top)
        self.rect.bottom = min(settings.SCREEN_HEIGHT, self.rect.bottom)

        if self.is_invincible:
            self._blink_timer += 1
            if self._blink_timer >= 5:
                self._blink_timer = 0
                self._blink_visible = not self._blink_visible
        else:
            self._blink_visible = True

        self.update_drones()

    def shoot(self, bullet_group: pygame.sprite.Group) -> list[Bullet]:
        """Projektile erzeugen; Drohnen feuern mit, wenn der Spieler schießt."""
        now = pygame.time.get_ticks()
        if now - self._last_shot < self._get_shoot_cooldown():
            return []

        bullets = self._create_bullets_for_level()
        for bullet in bullets:
            bullet_group.add(bullet)

        self._last_shot = now
        return bullets

    def draw(self, surface: pygame.Surface) -> None:
        """Drohnen, Schild-Kreis und Spieler zeichnen."""
        for drone in self.drones:
            surface.blit(drone.image, drone.rect)

        if self.shield_active:
            pulse = abs(math.sin(pygame.time.get_ticks() * 0.008))
            shield_radius = max(self.rect.width, self.rect.height) // 2 + 8 + int(pulse * 4)
            ring_color = (
                settings.COLOR_SHIELD_RING[0],
                settings.COLOR_SHIELD_RING[1],
                min(255, settings.COLOR_SHIELD_RING[2] + int(pulse * 60)),
            )
            pygame.draw.circle(
                surface,
                ring_color,
                self.rect.center,
                shield_radius,
                2,
            )

        if self.magnet_active:
            pulse = abs(math.sin(pygame.time.get_ticks() * 0.012))
            magnet_radius = 34 + int(pulse * 6)
            pygame.draw.circle(
                surface,
                settings.COLOR_MAGNET,
                self.rect.center,
                magnet_radius,
                1,
            )

        if self._blink_visible:
            if abs(self._tilt_angle) > 0.5:
                rotated = pygame.transform.rotate(self.image, self._tilt_angle)
                draw_rect = rotated.get_rect(center=self.rect.center)
                surface.blit(rotated, draw_rect)
            else:
                surface.blit(self.image, self.rect)
