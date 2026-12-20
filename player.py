"""Spieler-Raumschiff."""

import math

import pygame

import settings
from assets import Assets
from weapons import WeaponType, create_bullets, get_cooldown, WEAPON_NAMES


class Player(pygame.sprite.Sprite):
    """Steuerbares Raumschiff am unteren Bildschirmrand."""

    def __init__(self):
        super().__init__()
        self.image = Assets.player_ship.copy()
        self.rect = self.image.get_rect(
            midbottom=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT - 20)
        )
        self.weapon_type = WeaponType.BLASTER
        self.weapon_level = 1
        self.drones: list = []
        self.shield_active = False
        self.magnet_active_until = 0
        self.rapid_active_until = 0
        self._last_shot = 0
        self.invincible_until = 0
        self._blink_visible = True
        self._blink_timer = 0
        self._tilt_angle = 0.0

    @property
    def is_invincible(self) -> bool:
        """True, wenn der Spieler gerade unverwundbar ist."""
        return pygame.time.get_ticks() < self.invincible_until

    @property
    def rapid_active(self) -> bool:
        """True während Rapid-Fire-Buff."""
        return pygame.time.get_ticks() < self.rapid_active_until

    @property
    def magnet_active(self) -> bool:
        """True, solange der Magnet-Modus läuft."""
        return pygame.time.get_ticks() < self.magnet_active_until

    def make_invincible(self, duration_ms: int | None = None) -> None:
        """Kurze Unverwundbarkeit nach Treffer aktivieren."""
        ms = duration_ms if duration_ms is not None else settings.INVINCIBILITY_MS
        self.invincible_until = pygame.time.get_ticks() + ms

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

    def activate_rapid(self) -> None:
        """Rapid-Fire-Buff — doppelte Feuerrate für begrenzte Zeit."""
        self.rapid_active_until = (
            pygame.time.get_ticks() + settings.RAPID_DURATION_MS
        )

    def equip_weapon(self, weapon_type: str) -> bool:
        """Neue Waffe ausrüsten oder Stufe erhöhen, wenn bereits aktiv."""
        if weapon_type == self.weapon_type:
            return self.upgrade_weapon()
        self.weapon_type = weapon_type
        self.weapon_level = 1
        return True

    def upgrade_weapon(self) -> bool:
        """Aktuelle Waffe um 1 Stufe verbessern."""
        if self.weapon_level >= settings.MAX_WEAPON_LEVEL:
            return False
        self.weapon_level += 1
        return True

    def downgrade_weapon(self) -> None:
        """Waffenstufe senken (minimal Stufe 1)."""
        self.weapon_level = max(1, self.weapon_level - 1)

    def get_weapon_label(self) -> str:
        """Anzeigename mit Stufe für die UI."""
        name = WEAPON_NAMES.get(self.weapon_type, "Waffe")
        return f"{name} {self.weapon_level}/{settings.MAX_WEAPON_LEVEL}"

    def add_drone(self):
        """Neue Drohne spawnen, bis maximal zwei Begleiter."""
        from drone import Drone

        if len(self.drones) >= settings.MAX_DRONES:
            return None
        drone = Drone(self, len(self.drones))
        self.drones.append(drone)
        return drone

    def update_drones(self) -> None:
        """Alle aktiven Drohnen der Spielerbewegung folgen lassen."""
        for drone in self.drones:
            drone.update()

    def update(self, keys: pygame.key.ScancodeWrapper, movement=(0, 0)) -> None:
        """Bewegung per Pfeiltasten, WASD oder Ziehgeste; Position an Bildschirmränder clampen."""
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

        self.rect.move_ip(round(movement[0]), round(movement[1]))
        left = left or movement[0] < 0
        right = right or movement[0] > 0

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

    def shoot(self, bullet_group: pygame.sprite.Group) -> list:
        """Projektile gemäß aktueller Waffe erzeugen."""
        now = pygame.time.get_ticks()
        cooldown = get_cooldown(self.weapon_type, self.weapon_level, self.rapid_active)
        if now - self._last_shot < cooldown:
            return []

        bullets = create_bullets(
            self.weapon_type, self.weapon_level, self.rect.centerx, self.rect.top
        )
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

        if self.rapid_active:
            pulse = abs(math.sin(pygame.time.get_ticks() * 0.015))
            rapid_radius = 28 + int(pulse * 4)
            pygame.draw.circle(
                surface,
                settings.COLOR_RAPID,
                self.rect.center,
                rapid_radius,
                1,
            )

        if self._blink_visible:
            if abs(self._tilt_angle) > 0.5:
                rotated = pygame.transform.rotate(self.image, self._tilt_angle)
                draw_rect = rotated.get_rect(center=self.rect.center)
                surface.blit(rotated, draw_rect)
            else:
                surface.blit(self.image, self.rect)
