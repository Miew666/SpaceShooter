"""Zentrale Spielkonstanten — hier Balance-Werte anpassen, ohne Game-Logik zu ändern."""

# Fenster — virtuelle Spielfeld-Auflösung (Vollbild skaliert diese Surface)
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FPS = 60

# Farben (RGB)
COLOR_BLACK = (0, 0, 0)
COLOR_WHITE = (255, 255, 255)
COLOR_GRAY = (180, 180, 180)
COLOR_PLAYER = (50, 150, 255)
COLOR_PLAYER_ACCENT = (200, 230, 255)
COLOR_ENEMY = (220, 50, 50)
COLOR_ENEMY_ACCENT = (255, 120, 120)
COLOR_BULLET = (255, 255, 80)

# Gegner-Projektile — Grunt (rot, geradeaus)
COLOR_GRUNT_LASER = (220, 50, 50)
GRUNT_LASER_SPEED = 6
GRUNT_LASER_WIDTH = 8
GRUNT_LASER_HEIGHT = 24
GRUNT_SHOOT_MS = 2000

# Sniper (gelb, gezielt, schnell)
COLOR_SNIPER_BEAM = (255, 255, 80)
SNIPER_BEAM_SPEED = 9
SNIPER_BEAM_WIDTH = 6
SNIPER_BEAM_HEIGHT = 28
SNIPER_SHOOT_MS = 4000

# Scatter (violett, Fächer, langsam)
COLOR_SCATTER_ORB = (120, 80, 255)
SCATTER_ORB_SPEED = 4
SCATTER_ORB_SIZE = 20
SCATTER_FAN_ANGLE = 22  # Grad links/rechts vom Mittelstrahl
SCATTER_SHOOT_MS = 3000

# Gegner-Farben (Schiff-Grafik)
COLOR_SNIPER = (50, 200, 80)
COLOR_SNIPER_ACCENT = (150, 255, 150)
COLOR_SCATTER = (100, 60, 200)
COLOR_SCATTER_ACCENT = (180, 140, 255)

# Spieler
PLAYER_SPEED = 5
PLAYER_WIDTH = 48
PLAYER_HEIGHT = 48
STARTING_LIVES = 3
INVINCIBILITY_MS = 1500  # Unverwundbarkeit nach Treffer (Millisekunden)

# Projektile
BULLET_SPEED = 10
BULLET_WIDTH = 8
BULLET_HEIGHT = 24
BULLET_COOLDOWN = 250  # Stufe 1–3: Mindestabstand zwischen Schüssen (ms)
BULLET_COOLDOWN_L4 = 150  # Stufe 4: schnellere Feuerrate
BULLET_COOLDOWN_L5 = 120  # Stufe 5: ultimative Feuerrate
DUAL_SHOT_OFFSET = 14  # Abstand der beiden Strahlen bei Stufe 2
FAN_ANGLE_L3 = 12  # Fächer-Winkel für Stufe 3 und 4 (Grad)

# Plasmastrahl (Laser-Stufe 5)
PLASMA_WIDTH = 16
PLASMA_HEIGHT = 40
PLASMA_SPEED = 12
COLOR_PLASMA = (80, 200, 255)
COLOR_PLASMA_CORE = (200, 255, 255)

# Laser-Stufen & Power-Ups
MAX_LASER_LEVEL = 5
LASER_HIT_INVINCIBILITY_MS = 1000  # Unverwundbarkeit nach Laser-Stufen-Verlust
POWERUP_DROP_CHANCE = 0.25  # 25 % Drop-Chance → je ~5 % pro Typ (0.25 × 0.2)
POWERUP_SPEED = 2
POWERUP_SIZE = 32
# Gleichverteilung: jeder Typ ~5 % pro zerstörtem Gegner
POWERUP_WEIGHT_LASER = 0.2
POWERUP_WEIGHT_DRONE = 0.2
POWERUP_WEIGHT_SHIELD = 0.2
POWERUP_WEIGHT_BOMB = 0.2
POWERUP_WEIGHT_MAGNET = 0.2
POWERUP_MAX_BONUS_SCORE = 50  # Punkte, wenn Power-Up bereits auf Maximum ist
FEEDBACK_DURATION_MS = 1200  # Anzeigedauer für MAX-/Effekt-Hinweise
COLOR_POWERUP = (50, 220, 80)
COLOR_POWERUP_GLOW = (150, 255, 150)
COLOR_DRONE = (100, 180, 255)
COLOR_SHIELD_RING = (80, 160, 255)
COLOR_BOMB = (255, 80, 60)
COLOR_MAGNET = (255, 215, 80)

# Magnet-Modus
MAGNET_DURATION_MS = 8000
MAGNET_RANGE = 220
MAGNET_PULL_SPEED = 6

# Drohnen (Wingmen)
MAX_DRONES = 2
DRONE_WIDTH = 28
DRONE_HEIGHT = 28
DRONE_OFFSET_LEFT = (-40, 6)
DRONE_OFFSET_RIGHT = (40, 6)
DRONE_BULLET_SPEED = 7
DRONE_BULLET_WIDTH = 5
DRONE_BULLET_HEIGHT = 14
DRONE_SCORE_PER_HIT = 5

# Gegner & Wellen
ENEMY_SPEED = 2
ENEMY_WIDTH = 48
ENEMY_HEIGHT = 48
ENEMY_SPAWN_INTERVAL = 2000  # Basis-Spawnintervall (ms) — sinkt mit der Welle
ENEMY_SPAWN_INTERVAL_MIN = 900  # Untergrenze Spawnintervall
SPAWN_INTERVAL_REDUCTION_PER_WAVE = 80  # Pro Welle schneller spawnen
ENEMIES_PER_WAVE = 4  # Basis-Gegner pro Spawn
ENEMIES_PER_WAVE_MAX = 12  # Obergrenze Gegner pro Spawn
ENEMIES_GROWTH_EVERY_N_WAVES = 2  # Alle N Wellen +1 Gegner
WAVE_DURATION_MS = 12000  # Alle 12 Sekunden steigt die Wellennummer

# Punkte
SCORE_PER_HIT = 10

# Sternenhintergrund
STAR_COUNT = 120

# Partikel-Explosionen
PARTICLE_LIFETIME_MS = 500
PARTICLE_COUNT_MIN = 15
PARTICLE_COUNT_MAX = 20
PARTICLE_SIZE_MIN = 3
PARTICLE_SIZE_MAX = 8
PARTICLE_SPEED_MIN = 1.5
PARTICLE_SPEED_MAX = 5.5
PARTICLE_COLORS = [
    (255, 120, 50),
    (255, 180, 60),
    (255, 80, 40),
    (255, 220, 100),
    (255, 255, 180),
]
