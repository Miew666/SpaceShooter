"""Zentrale Spielklasse — Schleife, Spawning, Kollisionen und UI."""

import asyncio
import math
import platform
import random
import sys

import pygame

import settings
from assets import Assets
from audio import Audio
from enemy import ENEMY_TYPES, BossEnemy, ScatterEnemy, SniperEnemy
from floating_score import FloatingScore
from highscore import load_highscore, load_stats, save_highscore
from player import Player
from particle import spawn_explosion, spawn_engine_trail, spawn_hit_spark, spawn_pickup_spark
from powerup import PowerUp, PowerUpType
from starfield import Starfield
from weapons import WEAPON_COLORS, WEAPON_NAMES, WeaponType


PAUSE_BUTTON = pygame.Rect(680, 42, 110, 56)
PAUSE_MENU_Y = 280
PAUSE_MENU_SPACING = 40


class Game:
    """Steuert den gesamten Spielablauf."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Space Shooter")

        self.web = sys.platform == "emscripten"
        self.quit_requested = False
        display_info = pygame.display.Info()
        self.native_width = display_info.current_w
        self.native_height = display_info.current_h
        if self.web:
            self.native_width, self.native_height = 800, 600
        self.screen = pygame.display.set_mode(
            (self.native_width, self.native_height),
            pygame.RESIZABLE if self.web else pygame.FULLSCREEN,
        )

        # Virtuelle Spielfläche — Logik bleibt bei fester Auflösung
        self.game_surface = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
        )
        self._compute_display_rect()
        self.is_fullscreen = True

        Assets.load()
        Audio.init()
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 28)
        self.font_large = pygame.font.SysFont(None, 48)
        self.highscore, self.best_wave = load_stats()
        self._ui_cache: dict[str, tuple[str, pygame.Surface]] = {}
        self.show_title = True

        self.starfield = Starfield()
        self._reset_state(spawn_enemies=False)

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
        self.present_surface = pygame.Surface(self.display_rect.size)

    def _reset_state(self, spawn_enemies: bool = True) -> None:
        """Spielzustand für Neustart zurücksetzen."""
        self.player = Player()
        self.bullets = pygame.sprite.Group()
        self.enemy_lasers = pygame.sprite.Group()
        self.powerups = pygame.sprite.Group()
        self.particles = pygame.sprite.Group()
        self.floating_scores = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()

        self.score = 0
        self.kills = 0
        self.lives = settings.STARTING_LIVES
        self.game_over = False
        self.paused = False
        self.pause_selection = 0
        self._clear_touch()
        self.feedback_message = ""
        self.feedback_until = 0
        self.feedback_color = settings.COLOR_WHITE
        self.wave = 1
        self._game_start_time = pygame.time.get_ticks()
        self._last_spawn = pygame.time.get_ticks()
        self._ui_cache.clear()
        self._shake_until = 0
        self._shake_intensity = 0
        self._flash_until = 0
        self._flash_color = settings.BOMB_FLASH_COLOR
        self._combo_count = 0
        self._last_kill_time = 0
        self._next_extra_life_at = settings.EXTRA_LIFE_SCORE

        if spawn_enemies:
            self._spawn_enemies()

    def _start_game(self) -> None:
        """Neues Spiel von Titelbildschirm oder Neustart."""
        self.show_title = False
        self._reset_state(spawn_enemies=True)
        self.player.make_invincible(settings.START_GRACE_MS)

    def _enemy_speed_for_wave(self) -> float:
        """Gegnergeschwindigkeit steigt leicht mit der Welle."""
        return settings.ENEMY_SPEED + (self.wave - 1) * settings.ENEMY_SPEED_PER_WAVE

    def _trigger_shake(self, duration_ms: int, intensity: int) -> None:
        """Kurzes Bildschirm-Wackeln auslösen."""
        now = pygame.time.get_ticks()
        self._shake_until = max(self._shake_until, now + duration_ms)
        self._shake_intensity = max(self._shake_intensity, intensity)

    def _trigger_flash(self, duration_ms: int, color: tuple[int, int, int]) -> None:
        """Vollbild-Blitz (z. B. Smart Bomb)."""
        self._flash_until = pygame.time.get_ticks() + duration_ms
        self._flash_color = color

    def _get_shake_offset(self) -> tuple[int, int]:
        """Aktuellen Wackel-Offset für die Darstellung berechnen."""
        if pygame.time.get_ticks() >= self._shake_until:
            self._shake_intensity = 0
            return 0, 0
        intensity = self._shake_intensity
        return random.randint(-intensity, intensity), random.randint(-intensity, intensity)

    def _register_combo_kill(self) -> int:
        """Combo-Zähler erhöhen und Bonuspunkte für schnelle Kills zurückgeben."""
        now = pygame.time.get_ticks()
        if now - self._last_kill_time <= settings.COMBO_WINDOW_MS:
            self._combo_count += 1
        else:
            self._combo_count = 1
        self._last_kill_time = now

        bonus = (self._combo_count - 1) * settings.COMBO_BONUS_PER_STACK
        if self._combo_count >= settings.COMBO_FEEDBACK_MIN:
            self._show_feedback(
                f"Combo x{self._combo_count}! +{bonus}",
                settings.COLOR_MAGNET,
            )
        return bonus

    def _reset_combo(self) -> None:
        """Combo-Kette nach Spieler-Treffer zurücksetzen."""
        self._combo_count = 0
        self._last_kill_time = 0

    def _toggle_fullscreen(self) -> None:
        """Zwischen Vollbild und Fenstermodus wechseln (F11)."""
        self.is_fullscreen = not self.is_fullscreen
        if self.is_fullscreen:
            display_info = pygame.display.Info()
            self.native_width = display_info.current_w
            self.native_height = display_info.current_h
            self.screen = pygame.display.set_mode(
                (self.native_width, self.native_height),
                pygame.FULLSCREEN,
            )
        else:
            self.screen = pygame.display.set_mode(
                (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
            )
            self.native_width = settings.SCREEN_WIDTH
            self.native_height = settings.SCREEN_HEIGHT
        self._compute_display_rect()
        self._clear_touch()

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
            if self.wave in (5, 10, 15, 20):
                if self.wave % settings.BOSS_WAVE_INTERVAL != 0:
                    self._show_feedback(
                        f"Welle {self.wave} — Halte durch!",
                        settings.COLOR_MAGNET,
                    )
            else:
                self._show_feedback(f"Welle {self.wave}!", settings.COLOR_WHITE)
            Audio.play_wave()
            if self.wave % settings.BOSS_WAVE_INTERVAL == 0:
                self._spawn_boss()

    def _spawn_boss(self) -> None:
        """Boss-Gegner in der Bildschirmmitte spawnen."""
        if len(self.enemies) >= settings.MAX_ENEMIES_ON_SCREEN:
            return
        x = settings.SCREEN_WIDTH // 2 - settings.BOSS_WIDTH // 2
        boss = BossEnemy.spawn_at_top(
            speed=settings.BOSS_SPEED, x=x, y=-settings.BOSS_HEIGHT
        )
        self._scale_enemy_for_wave(boss)
        boss.shoot_interval = max(
            settings.ENEMY_SHOOT_INTERVAL_FLOOR,
            int(settings.BOSS_SHOOT_MS * max(
                settings.ENEMY_SHOOT_SCALE_MIN,
                1.0 - (self.wave - 1) * settings.ENEMY_SHOOT_SCALE_PER_WAVE,
            )),
        )
        self.enemies.add(boss)
        self._show_feedback(f"Welle {self.wave} — BOSS!", settings.COLOR_BOMB)
        self._trigger_shake(300, 6)

    def _compute_spawn_layout(self, count: int) -> list[tuple[int, int]]:
        """X/Y-Positionen für Spawn-Formationen berechnen."""
        margin = 40
        usable = settings.SCREEN_WIDTH - settings.ENEMY_WIDTH - 2 * margin
        formation = random.choice(["line", "v", "random"])

        if count <= 1 or formation == "random":
            return [
                (
                    random.randint(margin, margin + max(0, usable)),
                    -settings.ENEMY_HEIGHT - random.randint(0, 40),
                )
                for _ in range(count)
            ]

        if formation == "line":
            spacing = min(settings.ENEMY_WIDTH + 16, usable // max(1, count - 1))
            total_width = spacing * (count - 1)
            start_x = (settings.SCREEN_WIDTH - total_width) // 2
            return [
                (start_x + index * spacing, -settings.ENEMY_HEIGHT)
                for index in range(count)
            ]

        center_x = settings.SCREEN_WIDTH // 2 - settings.ENEMY_WIDTH // 2
        positions = []
        for index in range(count):
            spread = int((index - (count - 1) / 2) * 58)
            x = max(margin, min(margin + usable, center_x + spread))
            depth = abs(index - (count - 1) // 2) * 28
            positions.append((x, -settings.ENEMY_HEIGHT - depth))
        return positions

    def _maybe_make_elite(self, enemy) -> None:
        """Mit steigender Welle Elite-Gegner spawnen."""
        if self.wave < settings.ELITE_MIN_WAVE:
            return
        if random.random() < settings.ELITE_SPAWN_CHANCE:
            enemy.make_elite()

    def _scale_enemy_for_wave(self, enemy) -> None:
        """Gegner an aktuelle Welle anpassen — schneller und feuern öfter."""
        shoot_scale = max(
            settings.ENEMY_SHOOT_SCALE_MIN,
            1.0 - (self.wave - 1) * settings.ENEMY_SHOOT_SCALE_PER_WAVE,
        )
        enemy.shoot_interval = max(
            settings.ENEMY_SHOOT_INTERVAL_FLOOR,
            int(enemy.shoot_interval_ms * shoot_scale),
        )

    def _spawn_enemies(self) -> None:
        """Neue Gegner-Gruppe spawnen — respektiert Bildschirm-Limit."""
        if len(self.enemies) >= settings.MAX_ENEMIES_ON_SCREEN:
            return

        count = min(
            self._get_enemies_per_spawn(),
            settings.MAX_ENEMIES_ON_SCREEN - len(self.enemies),
        )
        speed = self._enemy_speed_for_wave()
        layout = self._compute_spawn_layout(count)
        for x, y in layout:
            enemy_cls = self._pick_enemy_class()
            enemy = enemy_cls.spawn_at_top(speed=speed, x=x, y=y)
            self._scale_enemy_for_wave(enemy)
            self._maybe_make_elite(enemy)
            self.enemies.add(enemy)

    def _clear_touch(self) -> None:
        """Laufende Finger- oder Mausgeste verwerfen."""
        self.touch_id = None
        self.touch_position = None
        self.touch_delta = [0.0, 0.0]

    def _pause(self) -> None:
        """Laufendes Spiel pausieren."""
        if self.show_title or self.game_over:
            return
        self.paused = True
        self.pause_selection = 0

    def _pause_options(self) -> list[tuple[str, str]]:
        """Einträge im Pause-Menü — im Browser gibt es kein Beenden."""
        options = [("Weiter", "Esc / Enter"), ("Neustart", "R")]
        if not self.web:
            options.append(("Beenden", "Q"))
        return options

    def _pointer_down(self, pointer_id, position) -> None:
        """Antippen oder Klicken: Menüs bedienen oder Steuerung beginnen."""
        if not self.display_rect.collidepoint(position):
            return
        x = (position[0] - self.display_rect.x) * settings.SCREEN_WIDTH / self.display_rect.width
        y = (position[1] - self.display_rect.y) * settings.SCREEN_HEIGHT / self.display_rect.height
        if self.game_over or self.show_title:
            self._start_game()
            return
        if self.paused:
            row = round((y - PAUSE_MENU_Y) / PAUSE_MENU_SPACING)
            self.pause_selection = row if 0 <= row < len(self._pause_options()) else 0
            self._clear_touch()
            if not self._activate_pause_selection():
                self.quit_requested = True
            return
        if PAUSE_BUTTON.collidepoint(x, y):
            self._pause()
            self._clear_touch()
            return
        if self.touch_id is None:
            self.touch_id = pointer_id
            self.touch_position = position

    def _pointer_move(self, pointer_id, position) -> None:
        """Ziehbewegung in Spielkoordinaten aufsummieren."""
        if pointer_id != self.touch_id or self.touch_position is None:
            return
        self.touch_delta[0] += (position[0] - self.touch_position[0]) * settings.SCREEN_WIDTH / self.display_rect.width
        self.touch_delta[1] += (position[1] - self.touch_position[1]) * settings.SCREEN_HEIGHT / self.display_rect.height
        self.touch_position = position

    def _handle_resize(self, width: int, height: int) -> None:
        """Darstellung an neue Fenstergröße oder Drehung anpassen."""
        self.native_width, self.native_height = max(1, width), max(1, height)
        if self.web:
            self.screen = pygame.display.set_mode(
                (self.native_width, self.native_height), pygame.RESIZABLE
            )
        self._compute_display_rect()
        self._clear_touch()

    def _handle_pointer_event(self, event) -> None:
        """Touch und Maus verarbeiten."""
        if event.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            position = (event.x * self.native_width, event.y * self.native_height)
            if event.type == pygame.FINGERDOWN:
                self._pointer_down(event.finger_id, position)
            elif event.type == pygame.FINGERMOTION:
                self._pointer_move(event.finger_id, position)
            elif event.finger_id == self.touch_id:
                self._clear_touch()
        elif not getattr(event, "touch", False):
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._pointer_down("mouse", event.pos)
            elif event.type == pygame.MOUSEMOTION:
                self._pointer_move("mouse", event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.touch_id == "mouse":
                    self._clear_touch()

    def _handle_events(self) -> bool:
        """Touch, Maus, Tastatur und Fenster-Events verarbeiten. False = Spiel beenden."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.VIDEORESIZE:
                self._handle_resize(event.w, event.h)
                continue
            if event.type == pygame.WINDOWFOCUSLOST:
                self._pause()
                self._clear_touch()
                continue
            if event.type != pygame.KEYDOWN:
                self._handle_pointer_event(event)
                if self.quit_requested:
                    return False
                continue

            if self.game_over:
                if event.key == pygame.K_r:
                    self._start_game()
                elif event.key == pygame.K_ESCAPE and not self.web:
                    return False
                continue

            if self.show_title:
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self._start_game()
                elif event.key == pygame.K_ESCAPE and not self.web:
                    return False
                continue

            if event.key == pygame.K_F11 and not self.web:
                self._toggle_fullscreen()
                continue

            if event.key == pygame.K_m:
                settings.SOUND_ENABLED = not settings.SOUND_ENABLED
                self._show_feedback(
                    "Ton an" if settings.SOUND_ENABLED else "Ton aus",
                    settings.COLOR_WHITE,
                )
                continue

            if self.paused:
                if event.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.paused = False
                elif event.key in (pygame.K_UP, pygame.K_w):
                    self.pause_selection = (self.pause_selection - 1) % len(self._pause_options())
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.pause_selection = (self.pause_selection + 1) % len(self._pause_options())
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if not self._activate_pause_selection():
                        return False
                elif event.key == pygame.K_r:
                    self.paused = False
                    self._start_game()
                elif event.key == pygame.K_q and not self.web:
                    return False
            elif event.key in (pygame.K_ESCAPE, pygame.K_p):
                self._pause()
                self._clear_touch()

        return True

    def _activate_pause_selection(self) -> bool:
        """Ausgewählte Pause-Menü-Option ausführen. False = Spiel beenden."""
        if self.pause_selection == 0:
            self.paused = False
        elif self.pause_selection == 1:
            self.paused = False
            self._start_game()
        else:
            return False
        return True

    def _damage_player(self) -> None:
        """Spieler verliert ein Leben (nur bei Laser-Stufe 1)."""
        self._reset_combo()
        self.lives -= 1
        self.player.make_invincible()
        self._trigger_shake(
            settings.SCREEN_SHAKE_DURATION_MS,
            settings.SCREEN_SHAKE_INTENSITY_HURT,
        )
        Audio.play_hurt()
        if self.lives <= 0:
            self.game_over = True
            self.highscore, self.best_wave = save_highscore(self.score, self.wave)
            Audio.play_game_over()

    def _hit_player(self) -> None:
        """Spieler wird getroffen — Laser-Stufe senken oder Leben verlieren."""
        self._reset_combo()
        if self.player.weapon_level > 1:
            self.player.downgrade_weapon()
            self.player.make_invincible(settings.LASER_HIT_INVINCIBILITY_MS)
            self._trigger_shake(
                settings.SCREEN_SHAKE_DURATION_MS,
                settings.SCREEN_SHAKE_INTENSITY_HURT,
            )
            Audio.play_hurt()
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

    def _pick_powerup_type(self) -> str:
        """Zufälligen Power-Up-Typ gemäß Gewichtung wählen."""
        roll = random.random()
        thresholds = [
            (PowerUpType.UPGRADE, settings.POWERUP_WEIGHT_UPGRADE),
            (PowerUpType.SPREAD, settings.POWERUP_WEIGHT_SPREAD),
            (PowerUpType.BEAM, settings.POWERUP_WEIGHT_BEAM),
            (PowerUpType.PULSE, settings.POWERUP_WEIGHT_PULSE),
            (PowerUpType.MISSILE, settings.POWERUP_WEIGHT_MISSILE),
            (PowerUpType.PLASMA, settings.POWERUP_WEIGHT_PLASMA),
            (PowerUpType.DRONE, settings.POWERUP_WEIGHT_DRONE),
            (PowerUpType.SHIELD, settings.POWERUP_WEIGHT_SHIELD),
            (PowerUpType.BOMB, settings.POWERUP_WEIGHT_BOMB),
            (PowerUpType.MAGNET, settings.POWERUP_WEIGHT_MAGNET),
            (PowerUpType.RAPID, settings.POWERUP_WEIGHT_RAPID),
            (PowerUpType.REPAIR, settings.POWERUP_WEIGHT_REPAIR),
        ]
        cumulative = 0.0
        for powerup_type, weight in thresholds:
            cumulative += weight
            if roll <= cumulative:
                return powerup_type
        return PowerUpType.UPGRADE

    def _apply_weapon_powerup(self, weapon_type: str) -> None:
        """Waffen-Power-Up — neue Waffe oder Stufe erhöhen."""
        if self.player.equip_weapon(weapon_type):
            name = WEAPON_NAMES.get(weapon_type, "Waffe")
            level = self.player.weapon_level
            color = WEAPON_COLORS.get(weapon_type, settings.COLOR_POWERUP)
            self._show_feedback(f"{name} Stufe {level}!", color)
            Audio.play_powerup()
        else:
            self._grant_max_bonus()

    def _apply_powerup(self, powerup: PowerUp) -> None:
        """Effekt des eingesammelten Power-Ups auslösen."""
        weapon_drops = {
            PowerUpType.UPGRADE: None,
            PowerUpType.SPREAD: WeaponType.SPREAD,
            PowerUpType.BEAM: WeaponType.BEAM,
            PowerUpType.PULSE: WeaponType.PULSE,
            PowerUpType.MISSILE: WeaponType.MISSILE,
            PowerUpType.PLASMA: WeaponType.PLASMA,
        }

        if powerup.type in weapon_drops:
            target = weapon_drops[powerup.type]
            if target is None:
                if not self.player.upgrade_weapon():
                    self._grant_max_bonus()
                else:
                    name = WEAPON_NAMES.get(self.player.weapon_type, "Waffe")
                    self._show_feedback(
                        f"{name} Stufe {self.player.weapon_level}!",
                        WEAPON_COLORS.get(self.player.weapon_type, settings.COLOR_POWERUP),
                    )
                    Audio.play_powerup()
            else:
                self._apply_weapon_powerup(target)
            return

        if powerup.type == PowerUpType.DRONE:
            if self.player.add_drone() is None:
                self._grant_max_bonus()
            else:
                Audio.play_powerup()
            return

        if powerup.type == PowerUpType.SHIELD:
            if not self.player.activate_shield():
                self._grant_max_bonus()
            else:
                Audio.play_shield()
            return

        if powerup.type == PowerUpType.BOMB:
            self._activate_smart_bomb()
            Audio.play_bomb()
            return

        if powerup.type == PowerUpType.MAGNET:
            self.player.activate_magnet()
            Audio.play_powerup()
            return

        if powerup.type == PowerUpType.RAPID:
            self.player.activate_rapid()
            self._show_feedback("Rapid Fire!", settings.COLOR_RAPID)
            Audio.play_powerup()
            return

        if powerup.type == PowerUpType.REPAIR:
            if self.lives >= settings.STARTING_LIVES + 2:
                self._grant_max_bonus()
            else:
                self.lives += 1
                self._show_feedback("Reparatur +1 Leben!", settings.COLOR_REPAIR)
                Audio.play_powerup()
            return

    def _add_score(self, points: int) -> None:
        """Punkte gutschreiben und Extraleben prüfen."""
        if points <= 0:
            return
        self.score += points
        self._check_extra_life()

    def _check_extra_life(self) -> None:
        """Extraleben bei Erreichen der Punkteschwelle."""
        while self.score >= self._next_extra_life_at:
            self.lives += 1
            self._next_extra_life_at += settings.EXTRA_LIFE_SCORE
            self._show_feedback("Extra Leben!", settings.COLOR_PLAYER)

    def _grant_max_bonus(self) -> None:
        """Bonuspunkte und MAX-Hinweis, wenn Power-Up nichts mehr bewirkt."""
        self._add_score(settings.POWERUP_MAX_BONUS_SCORE)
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
        self._trigger_flash(settings.BOMB_FLASH_DURATION_MS, settings.BOMB_FLASH_COLOR)
        self._trigger_shake(
            settings.BOMB_SHAKE_DURATION_MS,
            settings.BOMB_SHAKE_INTENSITY,
        )
        bomb_score = 0
        for enemy in list(self.enemies):
            bomb_score += getattr(enemy, "score_value", settings.SCORE_PER_HIT)
            self._destroy_enemy(enemy, play_sound=False)

        self._add_score(bomb_score)
        if bomb_score > 0:
            self._spawn_floating_score(
                settings.SCREEN_WIDTH // 2,
                settings.SCREEN_HEIGHT // 2,
                bomb_score,
                settings.COLOR_BOMB,
            )
            self._show_feedback(f"BOMB! +{bomb_score}", settings.COLOR_BOMB)

        for laser in list(self.enemy_lasers):
            laser.kill()
        Audio.play_explosion()

    def _destroy_enemy(
        self, enemy: pygame.sprite.Sprite, play_sound: bool = True
    ) -> None:
        """Gegner zerstören und Partikel-Explosion an seiner Position auslösen."""
        cx, cy = enemy.rect.centerx, enemy.rect.centery
        spawn_explosion(cx, cy, self.particles)
        self.kills += 1
        if getattr(enemy, "is_boss", False):
            self._show_feedback("BOSS besiegt!", settings.COLOR_BOMB)
            self._trigger_shake(350, 8)
        enemy.kill()
        self._check_kill_milestones()
        if play_sound:
            Audio.play_explosion()

    def _check_kill_milestones(self) -> None:
        """Feedback bei Abschuss-Meilensteinen."""
        milestones = {
            25: "25 Abschüsse!",
            50: "50 Abschüsse!",
            100: "Centurion!",
            200: "Ass!",
        }
        message = milestones.get(self.kills)
        if message:
            self._show_feedback(message, settings.COLOR_DRONE)

    def _spawn_floating_score(
        self, x: int, y: int, points: int, color: tuple[int, int, int] | None = None
    ) -> None:
        """Kurz eingeblendeten Punkte-Text an der Trefferposition erzeugen."""
        if points <= 0:
            return
        text = f"+{points}"
        score_popup = FloatingScore(
            x, y, text, color or settings.COLOR_WHITE
        )
        self.floating_scores.add(score_popup)

    def _score_enemy_hit(self, enemy: pygame.sprite.Sprite, bullet: pygame.sprite.Sprite) -> None:
        """Punkte für einen Gegner-Treffer gutschreiben."""
        if getattr(bullet, "weak", False):
            points = settings.DRONE_SCORE_PER_HIT
            self._add_score(points)
            self._spawn_floating_score(
                enemy.rect.centerx, enemy.rect.centery, points, settings.COLOR_DRONE
            )
        else:
            points = getattr(enemy, "score_value", settings.SCORE_PER_HIT)
            points += (self.wave - 1) * settings.WAVE_SCORE_BONUS
            combo_bonus = self._register_combo_kill()
            total = points + combo_bonus
            self._add_score(total)
            self._spawn_floating_score(
                enemy.rect.centerx,
                enemy.rect.centery,
                total,
                settings.COLOR_MAGNET if combo_bonus else settings.COLOR_WHITE,
            )

    def _hit_enemy(
        self, enemy: pygame.sprite.Sprite, bullet: pygame.sprite.Sprite
    ) -> None:
        """Gegner beschädigen — bei 0 HP zerstören und Punkte vergeben."""
        cx, cy = enemy.rect.centerx, enemy.rect.centery
        destroyed = enemy.take_damage(getattr(bullet, "damage", 1))
        if destroyed:
            self._destroy_enemy(enemy)
            self._score_enemy_hit(enemy, bullet)
            self._try_drop_powerup(cx, cy)
        else:
            spawn_hit_spark(cx, cy, self.particles)

    def _handle_bullet_enemy_collisions(self) -> None:
        """Spieler-Projektile gegen Gegner — Plasmastrahl durchdringt mehrere Ziele."""
        for bullet in list(self.bullets):
            hit_enemies = pygame.sprite.spritecollide(bullet, self.enemies, False)
            if not hit_enemies:
                continue

            for enemy in hit_enemies:
                self._hit_enemy(enemy, bullet)

            if not getattr(bullet, "pierce", False):
                bullet.kill()

    def _handle_collisions(self) -> None:
        """Kollisionen zwischen Projektilen, Gegnern, Power-Ups und Spieler prüfen."""
        self._handle_bullet_enemy_collisions()
        # Power-Ups einsammeln
        collected = pygame.sprite.spritecollide(self.player, self.powerups, True)
        for powerup in collected:
            spawn_pickup_spark(
                powerup.rect.centerx,
                powerup.rect.centery,
                self.particles,
                powerup.type,
            )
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
        self.starfield.update()
        self.particles.update()
        self.floating_scores.update()

        if self.paused or self.show_title:
            return

        if self.game_over:
            return

        keys = pygame.key.get_pressed()
        movement = tuple(self.touch_delta)
        self.touch_delta = [0.0, 0.0]
        self.player.update(keys, movement)

        if any(movement) or any(
            keys[key]
            for key in (
                pygame.K_LEFT,
                pygame.K_RIGHT,
                pygame.K_UP,
                pygame.K_DOWN,
                pygame.K_a,
                pygame.K_d,
                pygame.K_w,
                pygame.K_s,
            )
        ):
            if random.random() < settings.ENGINE_TRAIL_CHANCE:
                spawn_engine_trail(
                    self.player.rect.centerx,
                    self.player.rect.bottom,
                    self.particles,
                )

        if keys[pygame.K_SPACE] or self.touch_id is not None:
            new_bullets = self.player.shoot(self.bullets)
            if new_bullets:
                Audio.play_shoot()

        for drone in self.player.drones:
            drone.try_autoshoot(self.bullets)

        self.bullets.update(self.enemies)
        self.enemies.update()
        for powerup in self.powerups:
            powerup.update(self.player, self.player.magnet_active)

        # Gegner schießen lassen (jeder Typ mit eigenem Verhalten)
        for enemy in self.enemies:
            if len(self.enemy_lasers) >= settings.MAX_ENEMY_LASERS:
                break
            enemy.try_shoot(self.enemy_lasers, self.player)

        self.enemy_lasers.update()

        self._update_wave()

        # Spawn-Timer — Intervall sinkt mit steigender Welle
        now = pygame.time.get_ticks()
        if now - self._last_spawn >= self._get_spawn_interval():
            self._spawn_enemies()
            self._last_spawn = now

        self._handle_collisions()

    def _render_text(self, key: str, text: str, font: pygame.font.Font, color) -> pygame.Surface:
        """UI-Text cachen — nur neu rendern, wenn sich der Inhalt ändert."""
        cached = self._ui_cache.get(key)
        if cached is None or cached[0] != text:
            surface = font.render(text, True, color)
            self._ui_cache[key] = (text, surface)
            return surface
        return cached[1]

    def _draw_ui(self) -> None:
        """Score, Leben und Laser-Stufe oben anzeigen."""
        magnet_secs = max(
            0, (self.player.magnet_active_until - pygame.time.get_ticks()) // 1000
        )
        status_parts = []
        if self.player.shield_active:
            status_parts.append("Schild")
        if self.player.magnet_active:
            status_parts.append(f"Magnet {magnet_secs}s")
        if self.player.rapid_active:
            rapid_secs = max(
                0, (self.player.rapid_active_until - pygame.time.get_ticks()) // 1000
            )
            status_parts.append(f"Rapid {rapid_secs}s")
        status_parts.append(f"Gegner: {len(self.enemies)}")

        score_text = self._render_text(
            "score", f"Score: {self.score}", self.font, settings.COLOR_WHITE
        )
        wave_text = self._render_text(
            "wave", f"Welle: {self.wave}", self.font, settings.COLOR_WHITE
        )
        hs_text = self._render_text(
            "highscore",
            f"Rekord: {self.highscore}  |  Beste Welle: {self.best_wave}",
            self.font,
            settings.COLOR_GRAY,
        )
        weapon_color = WEAPON_COLORS.get(
            self.player.weapon_type, settings.COLOR_POWERUP
        )
        weapon_text = self._render_text(
            "weapon",
            self.player.get_weapon_label(),
            self.font,
            weapon_color,
        )
        drone_text = self._render_text(
            "drones",
            f"Drohnen: {len(self.player.drones)}/{settings.MAX_DRONES}",
            self.font,
            settings.COLOR_DRONE,
        )
        status_key = "status_" + "|".join(status_parts)
        status_text = self._render_text(
            status_key,
            " | ".join(status_parts) if status_parts else "",
            self.font,
            settings.COLOR_WHITE,
        )

        combo_key = f"combo_{self._combo_count}"
        if self._combo_count >= 2 and pygame.time.get_ticks() - self._last_kill_time <= settings.COMBO_WINDOW_MS:
            combo_text = self._render_text(
                combo_key,
                f"Combo x{self._combo_count}",
                self.font,
                settings.COLOR_MAGNET,
            )
            combo_rect = combo_text.get_rect(
                center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT - 30)
            )
            self.game_surface.blit(combo_text, combo_rect)
            self._draw_combo_timer()

        self.game_surface.blit(score_text, (10, 10))
        self.game_surface.blit(wave_text, (10, 36))
        self.game_surface.blit(hs_text, (10, 62))
        weapon_rect = weapon_text.get_rect(center=(settings.SCREEN_WIDTH // 2, 22))
        self.game_surface.blit(weapon_text, weapon_rect)
        self.game_surface.blit(drone_text, (10, 88))
        if status_parts:
            self.game_surface.blit(status_text, (10, 114))
        self._draw_life_pips()
        self._draw_wave_progress()

    def _draw_life_pips(self) -> None:
        """Leben als kleine Kreise oben rechts anzeigen."""
        for index in range(settings.STARTING_LIVES):
            x = settings.SCREEN_WIDTH - 18 - index * 22
            y = 18
            if index < self.lives:
                color = settings.COLOR_PLAYER
            else:
                color = (50, 50, 60)
            pygame.draw.circle(self.game_surface, color, (x, y), 8)
            pygame.draw.circle(self.game_surface, settings.COLOR_PLAYER_ACCENT, (x, y), 8, 1)

    def _draw_wave_progress(self) -> None:
        """Fortschrittsbalken bis zur nächsten Welle unten am Bildschirm."""
        if self.show_title or self.game_over:
            return

        elapsed_in_wave = (pygame.time.get_ticks() - self._game_start_time) % settings.WAVE_DURATION_MS
        progress = elapsed_in_wave / settings.WAVE_DURATION_MS
        bar_y = settings.SCREEN_HEIGHT - settings.WAVE_PROGRESS_MARGIN
        bar_width = settings.SCREEN_WIDTH - 2 * settings.WAVE_PROGRESS_MARGIN
        filled_width = int(bar_width * progress)
        bar_rect = pygame.Rect(
            settings.WAVE_PROGRESS_MARGIN,
            bar_y,
            bar_width,
            settings.WAVE_PROGRESS_BAR_HEIGHT,
        )
        pygame.draw.rect(self.game_surface, (40, 40, 50), bar_rect)
        if filled_width > 0:
            fill_rect = pygame.Rect(
                settings.WAVE_PROGRESS_MARGIN,
                bar_y,
                filled_width,
                settings.WAVE_PROGRESS_BAR_HEIGHT,
            )
            pygame.draw.rect(self.game_surface, settings.COLOR_PLAYER, fill_rect)

    def _draw_combo_timer(self) -> None:
        """Verbleibende Combo-Zeit als schmaler Balken."""
        remaining = settings.COMBO_WINDOW_MS - (
            pygame.time.get_ticks() - self._last_kill_time
        )
        if remaining <= 0:
            return
        ratio = remaining / settings.COMBO_WINDOW_MS
        bar_width = 80
        bar_x = settings.SCREEN_WIDTH // 2 - bar_width // 2
        bar_y = settings.SCREEN_HEIGHT - 14
        pygame.draw.rect(self.game_surface, (40, 40, 50), (bar_x, bar_y, bar_width, 3))
        pygame.draw.rect(
            self.game_surface,
            settings.COLOR_MAGNET,
            (bar_x, bar_y, int(bar_width * ratio), 3),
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
        overlay = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT), pygame.SRCALPHA
        )
        overlay.fill((0, 0, 0, 120))
        self.game_surface.blit(overlay, (0, 0))

        is_record = self.score >= self.highscore and self.score > 0
        title = "Neuer Rekord!" if is_record else "Game Over"
        title_surf = self.font_large.render(title, True, settings.COLOR_MAGNET if is_record else settings.COLOR_WHITE)
        title_rect = title_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2 - 40))
        self.game_surface.blit(title_surf, title_rect)

        score_surf = self.font.render(f"Punkte: {self.score}", True, settings.COLOR_WHITE)
        score_rect = score_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2 + 10))
        self.game_surface.blit(score_surf, score_rect)

        wave_surf = self.font.render(f"Welle erreicht: {self.wave}", True, settings.COLOR_GRAY)
        wave_rect = wave_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2 + 38))
        self.game_surface.blit(wave_surf, wave_rect)

        kills_surf = self.font.render(f"Abschüsse: {self.kills}", True, settings.COLOR_GRAY)
        kills_rect = kills_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2 + 66))
        self.game_surface.blit(kills_surf, kills_rect)

        hint = self.font.render("Tippen oder R = Neustart" if self.web else "Klick oder R = Neustart  |  Esc = Beenden", True, settings.COLOR_GRAY)
        hint_rect = hint.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT // 2 + 106))
        self.game_surface.blit(hint, hint_rect)

    def _draw_title_screen(self) -> None:
        """Startbildschirm vor dem ersten Spiel."""
        overlay = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT), pygame.SRCALPHA
        )
        overlay.fill((0, 0, 0, 160))
        self.game_surface.blit(overlay, (0, 0))

        title = self.font_large.render("Space Shooter", True, settings.COLOR_PLAYER_ACCENT)
        pulse = abs(math.sin(pygame.time.get_ticks() * 0.003))
        title_y = 200 + int(pulse * 6)
        title_rect = title.get_rect(center=(settings.SCREEN_WIDTH // 2, title_y))
        self.game_surface.blit(title, title_rect)

        lines = [
            "Pfeiltasten / WASD — Bewegen  |  Leertaste — Schießen",
            "Finger oder Maus ziehen — Bewegen und Schießen",
            "Esc / P — Pause  |  M — Ton" + ("" if self.web else "  |  F11 — Vollbild"),
            "Grüner Blitz — Waffen-Upgrade",
            "Farbige Blitze/Sterne — Neue Waffe",
            "Alle 10 Wellen erscheint ein Boss!",
        ]
        for i, line in enumerate(lines):
            text = self.font.render(line, True, settings.COLOR_GRAY)
            rect = text.get_rect(center=(settings.SCREEN_WIDTH // 2, 268 + i * 28))
            self.game_surface.blit(text, rect)

        start = self.font.render(
            f"Tippen / Enter — Starten   |   Rekord: {self.highscore}   Welle: {self.best_wave}",
            True,
            settings.COLOR_WHITE,
        )
        start_rect = start.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT - 80))
        self.game_surface.blit(start, start_rect)

    def _draw_pause_menu(self) -> None:
        """Halbtransparentes Overlay mit Pause-Menü."""
        overlay = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT), pygame.SRCALPHA
        )
        overlay.fill((0, 0, 0, 170))
        self.game_surface.blit(overlay, (0, 0))

        title = self.font_large.render("Pause", True, settings.COLOR_WHITE)
        title_rect = title.get_rect(center=(settings.SCREEN_WIDTH // 2, 150))
        self.game_surface.blit(title, title_rect)

        stats = self.font.render(
            f"Score: {self.score}  |  Welle: {self.wave}  |  Kills: {self.kills}",
            True,
            settings.COLOR_GRAY,
        )
        stats_rect = stats.get_rect(center=(settings.SCREEN_WIDTH // 2, 200))
        self.game_surface.blit(stats, stats_rect)

        options = self._pause_options()
        for index, (label, hint) in enumerate(options):
            selected = index == self.pause_selection
            color = settings.COLOR_WHITE if selected else settings.COLOR_GRAY
            prefix = "> " if selected else "  "
            text = self.font.render(f"{prefix}{label}  ({hint})", True, color)
            text_rect = text.get_rect(center=(settings.SCREEN_WIDTH // 2, PAUSE_MENU_Y + index * PAUSE_MENU_SPACING))
            self.game_surface.blit(text, text_rect)

        hint = self.font.render("Antippen oder Pfeiltasten / W-S und Enter", True, settings.COLOR_GRAY)
        hint_rect = hint.get_rect(center=(settings.SCREEN_WIDTH // 2, settings.SCREEN_HEIGHT - 60))
        self.game_surface.blit(hint, hint_rect)

    def _draw_enemies(self) -> None:
        """Gegner mit Elite-Rahmen und Treffer-Blitz zeichnen."""
        now = pygame.time.get_ticks()
        for enemy in self.enemies:
            if now < enemy._hit_flash_until:
                flash = enemy.image.copy()
                flash.fill((80, 80, 80), special_flags=pygame.BLEND_RGBA_ADD)
                self.game_surface.blit(flash, enemy.rect)
            else:
                self.game_surface.blit(enemy.image, enemy.rect)

            if enemy.is_elite:
                pygame.draw.rect(
                    self.game_surface, settings.COLOR_MAGNET, enemy.rect, 2
                )
            elif getattr(enemy, "is_boss", False):
                pygame.draw.rect(
                    self.game_surface, settings.COLOR_BOSS, enemy.rect, 3
                )

            if enemy.max_hp > 1:
                bar_w = enemy.rect.width
                ratio = max(0, enemy.hp / enemy.max_hp)
                bar_x = enemy.rect.left
                bar_y = enemy.rect.top - 6
                bar_color = (
                    settings.COLOR_BOSS
                    if getattr(enemy, "is_boss", False)
                    else settings.COLOR_MAGNET
                )
                pygame.draw.rect(
                    self.game_surface,
                    (40, 40, 50),
                    (bar_x, bar_y, bar_w, 4),
                )
                if ratio > 0:
                    pygame.draw.rect(
                        self.game_surface,
                        bar_color,
                        (bar_x, bar_y, int(bar_w * ratio), 4),
                    )

    def _draw_telegraphs(self) -> None:
        """Warn-Linien vor Sniper- und Scatter-Schüssen."""
        player_center = self.player.rect.center
        for enemy in self.enemies:
            if not enemy.is_telegraphing():
                continue

            origin = (enemy.rect.centerx, enemy.rect.bottom)
            pulse = abs(math.sin(pygame.time.get_ticks() * 0.02))
            alpha = int(120 + pulse * 80)

            if isinstance(enemy, SniperEnemy):
                self._draw_telegraph_line(origin, player_center, settings.COLOR_SNIPER_BEAM, alpha)
            elif isinstance(enemy, ScatterEnemy):
                for angle in (-settings.SCATTER_FAN_ANGLE, 0, settings.SCATTER_FAN_ANGLE):
                    rad = math.radians(angle)
                    target = (
                        origin[0] + int(math.sin(rad) * 120),
                        origin[1] + int(math.cos(rad) * 120),
                    )
                    self._draw_telegraph_line(
                        origin, target, settings.COLOR_SCATTER_ORB, alpha
                    )

    def _draw_telegraph_line(
        self,
        start: tuple[int, int],
        end: tuple[int, int],
        color: tuple[int, int, int],
        alpha: int,
    ) -> None:
        dim = (
            max(0, min(255, color[0] * alpha // 255)),
            max(0, min(255, color[1] * alpha // 255)),
            max(0, min(255, color[2] * alpha // 255)),
        )
        pygame.draw.line(self.game_surface, dim, start, end, 2)

    def _draw_bullets(self) -> None:
        """Spieler-Projektile zeichnen — Leuchteffekt je Waffentyp."""
        for bullet in self.bullets:
            if bullet.weak:
                self.game_surface.blit(bullet.image, bullet.rect)
                continue

            glow_size = 8 if bullet.kind in ("plasma", "pulse", "missile") else 6
            glow = pygame.Surface(
                (bullet.rect.width + glow_size, bullet.rect.height + glow_size),
                pygame.SRCALPHA,
            )
            glow_color = getattr(bullet, "glow_color", settings.COLOR_BULLET)
            alpha = 90 if bullet.kind in ("plasma", "pulse") else 55
            pygame.draw.ellipse(
                glow,
                (*glow_color, alpha),
                glow.get_rect(),
            )
            glow_rect = glow.get_rect(center=bullet.rect.center)
            self.game_surface.blit(glow, glow_rect)
            self.game_surface.blit(bullet.image, bullet.rect)

    def _draw_enemy_lasers(self) -> None:
        """Gegner-Projektile mit Leuchteffekt zeichnen."""
        for laser in self.enemy_lasers:
            glow = pygame.Surface(
                (laser.rect.width + 6, laser.rect.height + 6),
                pygame.SRCALPHA,
            )
            glow_color = getattr(laser, "glow_color", settings.COLOR_GRUNT_LASER)
            pygame.draw.ellipse(
                glow,
                (*glow_color, 50),
                glow.get_rect(),
            )
            glow_rect = glow.get_rect(center=laser.rect.center)
            self.game_surface.blit(glow, glow_rect)
            self.game_surface.blit(laser.image, laser.rect)

    def _draw_powerups(self) -> None:
        """Power-Ups mit leichtem Puls-Effekt zeichnen."""
        if self.player.magnet_active:
            self._draw_magnet_lines()

        ticks = pygame.time.get_ticks()
        for powerup in self.powerups:
            pulse = 1.0 + 0.06 * abs(math.sin(ticks * 0.008 + powerup.rect.x))
            width = max(1, int(powerup.rect.width * pulse))
            height = max(1, int(powerup.rect.height * pulse))
            image = pygame.transform.scale(powerup.image, (width, height))
            draw_rect = image.get_rect(center=powerup.rect.center)
            self.game_surface.blit(image, draw_rect)

    def _draw_magnet_lines(self) -> None:
        """Magnetfeld-Linien zu nahen Power-Ups."""
        player_center = self.player.rect.center
        for powerup in self.powerups:
            dx = player_center[0] - powerup.rect.centerx
            dy = player_center[1] - powerup.rect.centery
            if math.hypot(dx, dy) > settings.MAGNET_RANGE:
                continue
            pygame.draw.line(
                self.game_surface,
                (255, 215, 80),
                player_center,
                powerup.rect.center,
                1,
            )

    def _draw(self) -> None:
        """Spiel auf virtuelle Surface zeichnen und skaliert auf Vollbild blitten."""
        self.game_surface.fill(settings.COLOR_BLACK)
        self.starfield.draw(self.game_surface)
        self._draw_telegraphs()
        self._draw_enemies()
        self._draw_powerups()
        self._draw_enemy_lasers()
        self._draw_bullets()
        self.particles.draw(self.game_surface)
        self.floating_scores.draw(self.game_surface)
        self.player.draw(self.game_surface)
        self._draw_ui()
        self._draw_feedback()
        if self.game_over:
            self._draw_game_over()
        elif self.show_title:
            self._draw_title_screen()
        elif self.paused:
            self._draw_pause_menu()
        else:
            self._draw_pause_button()

        self._draw_flash()

        self.screen.fill(settings.COLOR_BLACK)
        shake_x, shake_y = self._get_shake_offset()
        pygame.transform.scale(
            self.game_surface, self.display_rect.size, self.present_surface
        )
        blit_pos = (
            self.display_rect.x + shake_x,
            self.display_rect.y + shake_y,
        )
        self.screen.blit(self.present_surface, blit_pos)
        pygame.display.flip()
        if self.web and hasattr(platform, "window"):
            platform.window.canvas.setAttribute("aria-label", "Space Shooter Spielfeld")

    def _draw_pause_button(self) -> None:
        """Pause-Schaltfläche für Touch und Maus zeichnen."""
        pygame.draw.rect(self.game_surface, (30, 50, 80), PAUSE_BUTTON, border_radius=8)
        text = self._render_text("pause_button", "Pause", self.font, settings.COLOR_WHITE)
        self.game_surface.blit(text, text.get_rect(center=PAUSE_BUTTON.center))

    def _draw_flash(self) -> None:
        """Smart-Bomb-Blitz über die virtuelle Spielfläche legen."""
        remaining = self._flash_until - pygame.time.get_ticks()
        if remaining <= 0:
            return

        progress = remaining / settings.BOMB_FLASH_DURATION_MS
        alpha = int(220 * progress)
        flash = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT), pygame.SRCALPHA
        )
        flash.fill((*self._flash_color, alpha))
        self.game_surface.blit(flash, (0, 0))

    async def run(self) -> None:
        """Hauptspielschleife starten."""
        running = True
        while running:
            frame_start = pygame.time.get_ticks()
            running = self._handle_events()
            self._update()
            self._draw()
            if self.web:
                elapsed = (pygame.time.get_ticks() - frame_start) / 1000
                await asyncio.sleep(max(0, 1 / settings.FPS - elapsed))
            else:
                self.clock.tick(settings.FPS)
                await asyncio.sleep(0)
        pygame.quit()
