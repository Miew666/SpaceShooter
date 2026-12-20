"""Waffensystem — sechs Basistypen mit je drei Stufen und eigenem Schussmuster."""

from __future__ import annotations

import settings
from bullet import Bullet


class WeaponType:
    """Verfügbare Spieler-Waffen."""

    BLASTER = "blaster"
    SPREAD = "spread"
    BEAM = "beam"
    PULSE = "pulse"
    MISSILE = "missile"
    PLASMA = "plasma"


WEAPON_NAMES: dict[str, str] = {
    WeaponType.BLASTER: "Blaster",
    WeaponType.SPREAD: "Streuung",
    WeaponType.BEAM: "Strahl",
    WeaponType.PULSE: "Impuls",
    WeaponType.MISSILE: "Rakete",
    WeaponType.PLASMA: "Plasma",
}

WEAPON_COLORS: dict[str, tuple[int, int, int]] = {
    WeaponType.BLASTER: settings.COLOR_BULLET,
    WeaponType.SPREAD: (255, 220, 80),
    WeaponType.BEAM: settings.COLOR_PLAYER_ACCENT,
    WeaponType.PULSE: (255, 100, 80),
    WeaponType.MISSILE: settings.COLOR_BOMB,
    WeaponType.PLASMA: settings.COLOR_PLASMA,
}

# Abklingzeit pro Waffe und Stufe (ms)
WEAPON_COOLDOWNS: dict[str, tuple[int, int, int]] = {
    WeaponType.BLASTER: (250, 220, 190),
    WeaponType.SPREAD: (340, 300, 270),
    WeaponType.BEAM: (170, 145, 125),
    WeaponType.PULSE: (480, 420, 380),
    WeaponType.MISSILE: (520, 460, 420),
    WeaponType.PLASMA: (150, 130, 110),
}


def get_cooldown(weapon_type: str, level: int, rapid_active: bool = False) -> int:
    """Feuerrate für Waffentyp und Stufe."""
    tiers = WEAPON_COOLDOWNS.get(weapon_type, WEAPON_COOLDOWNS[WeaponType.BLASTER])
    index = max(0, min(level - 1, len(tiers) - 1))
    cooldown = tiers[index]
    if rapid_active:
        cooldown = max(60, cooldown // 2)
    return cooldown


def create_bullets(weapon_type: str, level: int, cx: int, top: int) -> list[Bullet]:
    """Projektile gemäß Waffe und Stufe erzeugen."""
    level = max(1, min(level, settings.MAX_WEAPON_LEVEL))
    builders = {
        WeaponType.BLASTER: _blaster_shots,
        WeaponType.SPREAD: _spread_shots,
        WeaponType.BEAM: _beam_shots,
        WeaponType.PULSE: _pulse_shots,
        WeaponType.MISSILE: _missile_shots,
        WeaponType.PLASMA: _plasma_shots,
    }
    builder = builders.get(weapon_type, _blaster_shots)
    return builder(level, cx, top)


def _blaster_shots(level: int, cx: int, top: int) -> list[Bullet]:
    if level == 1:
        return [Bullet.standard(cx, top)]
    if level == 2:
        offset = settings.DUAL_SHOT_OFFSET
        return [Bullet.standard(cx - offset, top), Bullet.standard(cx + offset, top)]
    angles = (-settings.FAN_ANGLE_L3, 0, settings.FAN_ANGLE_L3)
    return [Bullet.standard(cx, top, angle) for angle in angles]


def _spread_shots(level: int, cx: int, top: int) -> list[Bullet]:
    if level == 1:
        angles = (-18, 0, 18)
    elif level == 2:
        angles = (-24, -12, 0, 12, 24)
    else:
        angles = (-28, -18, -8, 0, 8, 18, 28)
    return [Bullet.spread(cx, top, angle) for angle in angles]


def _beam_shots(level: int, cx: int, top: int) -> list[Bullet]:
    if level == 1:
        offset = settings.DUAL_SHOT_OFFSET - 2
        return [Bullet.beam(cx - offset, top), Bullet.beam(cx + offset, top)]
    if level == 2:
        return [
            Bullet.beam(cx - 18, top),
            Bullet.beam(cx, top),
            Bullet.beam(cx + 18, top),
        ]
    return [
        Bullet.beam(cx - 22, top),
        Bullet.beam(cx - 8, top),
        Bullet.beam(cx + 8, top),
        Bullet.beam(cx + 22, top),
    ]


def _pulse_shots(level: int, cx: int, top: int) -> list[Bullet]:
    if level == 1:
        return [Bullet.pulse(cx, top)]
    if level == 2:
        offset = 12
        return [Bullet.pulse(cx - offset, top), Bullet.pulse(cx + offset, top)]
    return [
        Bullet.pulse(cx - 16, top, -6),
        Bullet.pulse(cx, top),
        Bullet.pulse(cx + 16, top, 6),
    ]


def _missile_shots(level: int, cx: int, top: int) -> list[Bullet]:
    if level == 1:
        return [Bullet.missile(cx, top)]
    if level == 2:
        return [Bullet.missile(cx - 14, top), Bullet.missile(cx + 14, top)]
    return [
        Bullet.missile(cx - 18, top, -4),
        Bullet.missile(cx, top),
        Bullet.missile(cx + 18, top, 4),
    ]


def _plasma_shots(level: int, cx: int, top: int) -> list[Bullet]:
    if level == 1:
        return [Bullet.plasma_beam(cx, top)]
    if level == 2:
        return [
            Bullet.plasma_beam(cx, top),
            Bullet.standard(cx - 20, top, -8),
            Bullet.standard(cx + 20, top, 8),
        ]
    return [
        Bullet.plasma_beam(cx, top, wide=True),
        Bullet.standard(cx - 24, top, -10),
        Bullet.standard(cx + 24, top, 10),
    ]
