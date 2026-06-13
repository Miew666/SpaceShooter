"""Zentrale Spielklasse — Schleife, Spawning, Kollisionen und UI."""

import random

import pygame

import settings
from assets import Assets
from enemy import ENEMY_TYPES
from player import Player
from particle import spawn_explosion
from powerup import PowerUp, PowerUpType
from starfield import Starfield


class Game:
    """Steuert den gesamten Spielablauf."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Space Shooter")

        display_info = pygame.display.Info()
        self.native_width = display_info.current_w
        self.native_height = display_info.current_h
        self.screen = pygame.display.set_mode(
            (self.native_width, self.native_height),
            pygame.FULLSCREEN,
        )

        # Virtuelle Spielfläche — Logik bleibt bei fester Auflösung
        self.game_surface = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
        )
        self._compute_display_rect()

        Assets.load()
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 28)
        self.font_large = pygame.font.SysFont(None, 48)

        self.starfield = Starfield()
        self._reset_state()

    def _compute_display_rect(self) -> None:
        """Skaliertes Ziel-Rechteck berechnen — Seitenverhältnis bleibt erhalten."""
        scale = min(
            self.native_width / settings.SCREEN_WIDTH,
            self.native_height / settings.SCREEN_HEIGHT,
        )
        scaled_width = int(settings.SCREEN_WIDTH * scale)
        scaled_height = int(settings.SCREEN_HEIGHT * scale)
        offset_x = (self.native_width - scaled_width) // 2
        offset_y = (self.native_height - scaled_height) // 2
        self.display_rect = pygame.Rect(
            offset_x, offset_y, scaled_width, scaled_height
        )

    def _reset_state(self) -> None:
        """Spielzustand für Neustart zurücksetzen."""
        self.player = Player()
        self.bullets = pygame.sprite.Group()
        self.enemy_lasers = pygame.sprite.Group()
        self.powerups = pygame.sprite.Group()
        self.particles = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.all_sprites = pygame.sprite.Group()

        self.score = 0
        self.lives = settings.STARTING_LIVES
        self.game_over = False
        self.paused = False
        self.pause_selection = 0
        self.feedback_message = ""
        self.feedback_until = 0
        self.feedback_color = settings.COLOR_WHITE
        self.wave = 1
        self._game_start_time = pygame.time.get_ticks()
        self._last_spawn = pygame.time.get_ticks()

        # Start-Horde sofort spawnen
        self._spawn_enemies()

    def _get_spawn_interval(self) -> int:
        """Spawnintervall abhängig von der aktuellen Welle."""
        reduction = (self.wave - 1) * settings.SPAWN_INTERVAL_REDUCTION_PER_WAVE
        return max(
            settings.ENEMY_SPAWN_INTERVAL_MIN,
            settings.ENEMY_SPAWN_INTERVAL - reduction,
        )

    def _get_enemies_per_spawn(self) -> int:
        """Anzahl Gegner pro Spawn — wächst mit der Welle."""
        bonus = (self.wave - 1) // settings.ENEMIES_GROWTH_EVERY_N_WAVES
        return min(settings.ENEMIES_PER_WAVE_MAX, settings.ENEMIES_PER_WAVE + bonus)

    def _pick_enemy_class(self):
        """Gegnertyp wählen — schwierigere Typen ab höheren Wellen häufiger."""
        if self.wave >= 6:
            pool = [
                ENEMY_TYPES[0],
                ENEMY_TYPES[1],
                ENEMY_TYPES[1],
                ENEMY_TYPES[2],
                ENEMY_TYPES[2],
            ]
        elif self.wave >= 3:
            pool = [
                ENEMY_TYPES[0],
                ENEMY_TYPES[0],
                ENEMY_TYPES[1],
                ENEMY_TYPES[2],
            ]
        else:
            pool = [
                ENEMY_TYPES[0],
                ENEMY_TYPES[0],
                ENEMY_TYPES[0],
                ENEMY_TYPES[1],
                ENEMY_TYPES[2],
            ]
        return random.choice(pool)

    def _update_wave(self) -> None:
        """Wellennummer anhand der Spielzeit erhöhen."""
        now = pygame.time.get_ticks()
        new_wave = 1 + (now - self._game_start_time) // settings.WAVE_DURATION_MS
        if new_wave > self.wave:
            self.wave = new_wave
            self._show_feedback(f"Welle {self.wave}!", settings.COLOR_WHITE)

    def _spawn_enemies(self) -> None:
        """Neue Gegner-Gruppe spawnen — Menge und Typ abhängig von der Welle."""
        for _ in range(self._get_enemies_per_spawn()):
            enemy_cls = self._pick_enemy_class()
            enemy = enemy_cls.spawn_at_top()
            self.enemies.add(enemy)
            self.all_sprites.add(enemy)

    def _handle_events(self) -> bool:
        """Tastatur- und Fenster-Events verarbeiten. False = Spiel beenden."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue

            if self.game_over:
                if event.key == pygame.K_r:
                    self._reset_state()
                elif event.key == pygame.K_ESCAPE:
                    return False
                continue

            if self.paused:
                if event.key == pygame.K_ESCAPE:
                    self.paused = False
                elif event.key in (pygame.K_UP, pygame.K_w):
                    self.pause_selection = (self.pause_selection - 1) % 3
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.pause_selection = (self.pause_selection + 1) % 3
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if not self._activate_pause_selection():
                        return False
                elif event.key == pygame.K_r:
                    self.paused = False
                    self._reset_state()
                elif event.key == pygame.K_q:
                    return False
            elif event.key == pygame.K_ESCAPE:
                self.paused = True
                self.pause_selection = 0

        return True

    def _activate_pause_selection(self) -> bool:
        """Ausgewählte Pause-Menü-Option ausführen. False = Spiel beenden."""
        if self.pause_selection == 0:
            self.paused = False
        elif self.pause_selection == 1:
            self.paused = False
            self._reset_state()
        else:
            return False
        return True

    def _damage_player(self) -> None:
        """Spieler verliert ein Leben (nur bei Laser-Stufe 1)."""
        self.lives -= 1
        self.player.make_invincible()
        if self.lives <= 0:
            self.game_over = True

    def _hit_player(self) -> None:
        """Spieler wird getroffen — Laser-Stufe senken oder Leben verlieren."""
        if self.player.laser_level > 1:
            self.player.downgrade_laser()
            self.player.make_invincible(settings.LASER_HIT_INVINCIBILITY_MS)
        else:
            self._damage_player()

    def _try_shield_block(self) -> bool:
        """Schutzschild verbrauchen und Treffer abfangen."""
        if self.player.shield_active:
            self.player.shield_active = False
            return True
        return False

    def _pick_powerup_type(self) -> str:
        """Zufälligen Power-Up-Typ gemäß Gewichtung wählen."""
        roll = random.random()
        thresholds = [
            (PowerUpType.LASER, settings.POWERUP_WEIGHT_LASER),
            (PowerUpType.DRONE, settings.POWERUP_WEIGHT_DRONE),
            (PowerUpType.SHIELD, settings.POWERUP_WEIGHT_SHIELD),
            (PowerUpType.BOMB, settings.POWERUP_WEIGHT_BOMB),
            (PowerUpType.MAGNET, settings.POWERUP_WEIGHT_MAGNET),
        ]
        cumulative = 0.0
        for powerup_type, weight in thresholds:
            cumulative += weight
            if roll <= cumulative:
                return powerup_type
        return PowerUpType.LASER

    def _try_drop_powerup(self, x: int, y: int) -> None:
        """Mit konfigurierter Chance ein Power-Up spawnen (~5 % pro Typ im Mittel)."""
        if random.random() >= settings.POWERUP_DROP_CHANCE:
            return

        powerup = PowerUp(x, y, self._pick_powerup_type())
        self.powerups.add(powerup)
        self.all_sprites.add(powerup)

    def _apply_powerup(self, powerup: PowerUp) -> None:
        """Effekt des eingesammelten Power-Ups auslösen."""
        if powerup.type == PowerUpType.DRONE:
            if self.player.add_drone() is None:
                self._grant_max_bonus()
            return

        if powerup.type == PowerUpType.SHIELD:
            if not self.player.activate_shield():
                self._grant_max_bonus()
            return

        if powerup.type == PowerUpType.BOMB:
            self._activate_smart_bomb()
            return

        if powerup.type == PowerUpType.MAGNET:
            self.player.activate_magnet()
            return

        if not self.player.upgrade_laser():
            self._grant_max_bonus()

    def _grant_max_bonus(self) -> None:
        """Bonuspunkte und MAX-Hinweis, wenn Power-Up nichts mehr bewirkt."""
        self.score += settings.POWERUP_MAX_BONUS_SCORE
        self._show_feedback(
            f"MAX! +{settings.POWERUP_MAX_BONUS_SCORE}",
            settings.COLOR_MAGNET,
        )

    def _show_feedback(self, message: str, color: tuple[int, int, int]) -> None:
        """Kurzen Hinweistext in der Bildschirmmitte anzeigen."""
        self.feedback_message = message
        self.feedback_color = color
        self.feedback_until = pygame.time.get_ticks() + settings.FEEDBACK_DURATION_MS

    def _activate_smart_bomb(self) -> None:
        """Alle Gegner und gegnerischen Projektile auf dem Bildschirm zerstören."""
        for enemy in list(self.enemies):
            cx, cy = enemy.rect.centerx, enemy.rect.centery
            self._destroy_enemy(enemy)
            self.score += settings.SCORE_PER_HIT

        for laser in list(self.enemy_lasers):
            laser.kill()

    def _destroy_enemy(self, enemy: pygame.sprite.Sprite) -> None:
        """Gegner zerstören und Partikel-Explosion an seiner Position auslösen."""
        cx, cy = enemy.rect.centerx, enemy.rect.centery
        spawn_explosion(cx, cy, self.particles)
        enemy.kill()

    def _score_enemy_hit(self, bullet: pygame.sprite.Sprite) -> None:
        """Punkte für einen Gegner-Treffer gutschreiben."""
        if getattr(bullet, "weak", False):
            self.score += settings.DRONE_SCORE_PER_HIT
        else:
            self.score += settings.SCORE_PER_HIT

    def _handle_bullet_enemy_collisions(self) -> None:
        """Spieler-Projektile gegen Gegner — Plasmastrahl durchdringt mehrere Ziele."""
        for bullet in list(self.bullets):
            hit_enemies = pygame.sprite.spritecollide(bullet, self.enemies, False)
            if not hit_enemies:
                continue

            for enemy in hit_enemies:
                cx, cy = enemy.rect.centerx, enemy.rect.centery
                self._destroy_enemy(enemy)
                self._score_enemy_hit(bullet)
                self._try_drop_powerup(cx, cy)

            if not getattr(bullet, "pierce", False):
                bullet.kill()

    def _handle_collisions(self) -> None:
        """Kollisionen zwischen Projektilen, Gegnern, Power-Ups und Spieler prüfen."""
        self._handle_bullet_enemy_collisions()
        # Power-Ups einsammeln
        collected = pygame.sprite.spritecollide(self.player, self.powerups, True)
        for powerup in collected:
            self._apply_powerup(powerup)

        if not self.player.is_invincible:
            # Gegner rammt Spieler
            colliding = pygame.sprite.spritecollide(
                self.player, self.enemies, False
            )
            if colliding:
                if self._try_shield_block():
                    for enemy in colliding:
                        self._destroy_enemy(enemy)
                else:
                    self._hit_player()
                    for enemy in colliding:
                        self._destroy_enemy(enemy)

        if not self.player.is_invincible:
            # Gegner-Schuss trifft Spieler
            laser_hits = pygame.sprite.spritecollide(
                self.player, self.enemy_lasers, True
            )
            if laser_hits:
                if not self._try_shield_block():
                    self._hit_player()

    def _update(self) -> None:
        """Spielzustand pro Frame aktualisieren."""
        if self.paused or self.game_over:
            return

        keys = pygame.key.get_pressed()
        self.player.update(keys)

        if keys[pygame.K_SPACE]:
            new_bullets = self.player.shoot(self.bullets)
            for bullet in new_bullets:
                self.all_sprites.add(bullet)

        self.bullets.update()
        self.enemies.update()
        for powerup in self.powerups:
            powerup.update(self.player, self.player.magnet_active)
        self.particles.update()

        # Gegner schießen lassen (jeder Typ mit eigenem Verhalten)
        for enemy in self.enemies:
            projectiles = enemy.try_shoot(self.enemy_lasers, self.player)
            for projectile in projectiles:
                self.all_sprites.add(projectile)

        self.enemy_lasers.update()

        self._update_wave()

        # Spawn-Timer — Intervall sinkt mit steigender Welle
        now = pygame.time.get_ticks()
        if now - self._last_spawn >= self._get_spawn_interval():
            self._spawn_enemies()
            self._last_spawn = now

        self._handle_collisions()

    def _draw_ui(self) -> None:
        """Score, Leben und Laser-Stufe oben anzeigen."""
        score_text = self.font.render(f"Score: {self.score}", True, settings.COLOR_WHITE)
        wave_text = self.font.render(f"Welle: {self.wave}", True, settings.COLOR_WHITE)
        lives_text = self.font.render(f"Leben: {self.lives}", True, settings.COLOR_WHITE)
        laser_text = self.font.render(
            f"Laser: {self.player.laser_level}/{settings.MAX_LASER_LEVEL}",
            True,
            settings.COLOR_POWERUP,
        )
        drone_text = self.font.render(
            f"Drohnen: {len(self.player.drones)}/{settings.MAX_DRONES}",
            True,
            settings.COLOR_DRONE,
        )
        status_parts = []
        if self.player.shield_active:
            status_parts.append("Schild")
        if self.player.magnet_active:
            status_parts.append("Magnet")
        status_text = self.font.render(
            " | ".join(status_parts) if status_parts else "",
            True,
            settings.COLOR_WHITE,
        )
        self.game_surface.blit(score_text, (10, 10))
        self.game_surface.blit(wave_text, (10, 36))
        laser_rect = laser_text.get_rect(center=(settings.SCREEN_WIDTH // 2, 22))
        self.game_surface.blit(laser_text, laser_rect)
        self.game_surface.blit(drone_text, (10, 62))
        if status_parts:
            self.game_surface.blit(status_text, (10, 88))
        self.game_surface.blit(
            lives_text,
            (settings.SCREEN_WIDTH - lives_text.get_width() - 10, 10),
        )

    def _draw_feedback(self) -> None:
        """Kurz eingeblendeten MAX-/Bonus-Hinweis zeichnen."""
        if pygame.time.get_ticks() >= self.feedback_until:
            return

        text = self.font_large.render(
            self.feedback_message, True, self.feedback_color
        )
        rect = text.get_rect(
            center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2 + 50)
        )
        self.game_surface.blit(text, rect)

    def _draw_game_over(self) -> None:
        """Game-Over-Hinweis zentriert anzeigen."""
        text = self.font_large.render(
            "Game Over - Drücke R für Neustart", True, settings.COLOR_WHITE
        )
        rect = text.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2))
        self.game_surface.blit(text, rect)

    def _draw_pause_menu(self) -> None:
        """Halbtransparentes Overlay mit Pause-Menü."""
        overlay = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT), pygame.SRCALPHA
        )
        overlay.fill((0, 0, 0, 170))
        self.game_surface.blit(overlay, (0, 0))

        title = self.font_large.render("Pause", True, settings.COLOR_WHITE)
        title_rect = title.get_rect(center=(settings.SCREEN_WIDTH // 2, 180))
        self.game_surface.blit(title, title_rect)

        options = [
            ("Weiter", "Esc / Enter"),
            ("Neustart", "R"),
            ("Beenden", "Q"),
        ]
        start_y = 260
        for index, (label, hint) in enumerate(options):
            selected = index == self.pause_selection
            color = settings.COLOR_WHITE if selected else settings.COLOR_GRAY
            prefix = "> " if selected else "  "
            text = self.font.render(f"{prefix}{label}  ({hint})", True, color)
            text_rect = text.get_rect(center=(settings.SCREEN_WIDTH // 2, start_y + index * 40))
            self.game_surface.blit(text, text_rect)

        hint = self.font.render("Pfeiltasten / W-S zum Navigieren", True, settings.COLOR_GRAY)
        hint_rect = hint.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT - 60))
        self.game_surface.blit(hint, hint_rect)

    def _draw(self) -> None:
        """Spiel auf virtuelle Surface zeichnen und skaliert auf Vollbild blitten."""
        self.game_surface.fill(settings.COLOR_BLACK)
        self.starfield.draw(self.game_surface)
        self.all_sprites.draw(self.game_surface)
        self.particles.draw(self.game_surface)
        self.player.draw(self.game_surface)
        self._draw_ui()
        self._draw_feedback()
        if self.game_over:
            self._draw_game_over()
        elif self.paused:
            self._draw_pause_menu()

        self.screen.fill(settings.COLOR_BLACK)
        scaled_surface = pygame.transform.scale(
            self.game_surface, self.display_rect.size
        )
        self.screen.blit(scaled_surface, self.display_rect.topleft)
        pygame.display.flip()

    def run(self) -> None:
        """Hauptspielschleife starten."""
        running = True
        while running:
            running = self._handle_events()
            self._update()
            self._draw()
            self.clock.tick(settings.FPS)
        pygame.quit()
