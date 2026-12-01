"""Deterministic, intentionally simple platform-game reference model.

This is a *behavioral oracle*, NOT an architecture specification and NOT HDL.
All coordinates and velocities are integers in 1/256-pixel units.
No external dependencies. Rendering/timing/electrical properties are out of scope.

Agents may revise this fixture by a documented decision plus updated tests.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

UNIT = 256
TILE = 16
TILE_U = TILE * UNIT
VIEW_WIDTH = 320
VIEW_HEIGHT = 240
MAP_WIDTH = 48
MAP_HEIGHT = 15
PLAYER_W = 12
PLAYER_H = 14
ENEMY_W = 12
ENEMY_H = 14
GROUND_ROW = 13
RUN_SPEED = 3 * UNIT       # E-C/1: was 2 px/frame
JUMP_SPEED = -8 * UNIT     # E-C/2: was -6 px/frame
GRAVITY = UNIT // 4
MAX_FALL = 6 * UNIT
ENEMY_SPEED = UNIT
INITIAL_LIVES = 3
AIR_JUMPS = 1          # extra jumps allowed while airborne (double jump)
GOAL_X = 45 * TILE_U

# World geometry: no graphics or existing-game assets are reproduced here.
SOLID_TILES = frozenset(
    [(x, y) for y in (13, 14) for x in range(MAP_WIDTH) if x not in range(18, 22)]
    + [(x, 9) for x in range(9, 14)]
    + [(x, 8) for x in range(27, 32)]
    + [(x, 11) for x in range(35, 38)]
)
INITIAL_COINS = frozenset({(6, 12), (11, 8), (29, 7), (36, 10), (43, 12)})


@dataclass(frozen=True)
class Controls:
    left: bool = False
    right: bool = False
    jump: bool = False


@dataclass(frozen=True)
class Player:
    x: int
    y: int
    vx: int = 0
    vy: int = 0
    on_ground: bool = True
    air_jumps: int = AIR_JUMPS


@dataclass(frozen=True)
class Enemy:
    x: int
    y: int
    vx: int = -ENEMY_SPEED
    alive: bool = True


@dataclass(frozen=True)
class State:
    frame: int
    player: Player
    enemies: tuple[Enemy, ...]
    coins: frozenset[tuple[int, int]]
    score: int
    lives: int
    camera_x: int
    won: bool = False
    game_over: bool = False


def new_game(*, lives: int = INITIAL_LIVES, score: int = 0, frame: int = 0) -> State:
    return State(
        frame=frame,
        player=Player(x=2 * TILE_U, y=GROUND_ROW * TILE_U - PLAYER_H * UNIT),
        enemies=(
            Enemy(x=15 * TILE_U, y=GROUND_ROW * TILE_U - ENEMY_H * UNIT),
            Enemy(x=33 * TILE_U, y=GROUND_ROW * TILE_U - ENEMY_H * UNIT),
        ),
        coins=INITIAL_COINS,
        score=score,
        lives=lives,
        camera_x=0,
        game_over=(lives <= 0),
    )


def _overlap(x1: int, y1: int, w1: int, h1: int,
             x2: int, y2: int, w2: int, h2: int) -> bool:
    return x1 < x2 + w2 and x1 + w1 > x2 and y1 < y2 + h2 and y1 + h1 > y2


def _collides(x: int, y: int, w: int, h: int) -> bool:
    if x < 0 or x + w > MAP_WIDTH * TILE_U or y < 0:
        return True
    # Falling below the map is intentionally allowed; death is resolved later.
    left, right = x // TILE_U, (x + w - 1) // TILE_U
    top, bottom = max(0, y // TILE_U), min(MAP_HEIGHT - 1, (y + h - 1) // TILE_U)
    for cy in range(top, bottom + 1):
        for cx in range(left, right + 1):
            if (cx, cy) in SOLID_TILES:
                return True
    return False


def _move(x: int, y: int, delta: int, *, horizontal: bool,
          w: int, h: int) -> tuple[int, int, bool]:
    """Returns (x, y, blocked). Walk at <=1-pixel increments, to avoid tunneling."""
    remaining = abs(delta)
    direction = 1 if delta >= 0 else -1
    while remaining:
        step = direction * min(remaining, UNIT)
        nx, ny = (x + step, y) if horizontal else (x, y + step)
        if _collides(nx, ny, w * UNIT, h * UNIT):
            return x, y, True
        x, y = nx, ny
        remaining -= abs(step)
    return x, y, False


def _move_enemy(enemy: Enemy) -> Enemy:
    if not enemy.alive:
        return enemy
    nx, _, blocked = _move(enemy.x, enemy.y, enemy.vx,
                           horizontal=True, w=ENEMY_W, h=ENEMY_H)
    # Enemy turns around at a wall or a platform edge.
    prospective_foot = nx + (ENEMY_W * UNIT // 2)
    support = _collides(prospective_foot, enemy.y + ENEMY_H * UNIT,
                        UNIT, UNIT)
    if blocked or not support:
        return replace(enemy, vx=-enemy.vx)
    return replace(enemy, x=nx)


def step(state: State, controls: Controls) -> State:
    """Apply exactly one simulation frame. No clocks, no side effects."""
    if state.game_over or state.won:
        return state

    frame = state.frame + 1
    player = state.player
    vx = RUN_SPEED * (int(controls.right) - int(controls.left))
    vy = player.vy
    air_jumps = player.air_jumps
    if controls.jump and (player.on_ground or air_jumps > 0):
        vy = JUMP_SPEED
        air_jumps = AIR_JUMPS if player.on_ground else air_jumps - 1
    vy = min(vy + GRAVITY, MAX_FALL)

    x, y, hit_x = _move(player.x, player.y, vx,
                        horizontal=True, w=PLAYER_W, h=PLAYER_H)
    x, y, hit_y = _move(x, y, vy,
                        horizontal=False, w=PLAYER_W, h=PLAYER_H)
    on_ground = hit_y and vy > 0
    if on_ground:
        air_jumps = AIR_JUMPS
    moved_player = Player(x=x, y=y, vx=0 if hit_x else vx,
                          vy=0 if hit_y else vy, on_ground=on_ground,
                          air_jumps=air_jumps)

    enemies = tuple(_move_enemy(enemy) for enemy in state.enemies)
    score = state.score
    collided_with_enemy = False
    updated_enemies = []
    for enemy in enemies:
        if enemy.alive and _overlap(
            x, y, PLAYER_W * UNIT, PLAYER_H * UNIT,
            enemy.x, enemy.y, ENEMY_W * UNIT, ENEMY_H * UNIT
        ):
            # Descending onto upper face; fixed rule for this baseline oracle.
            previous_feet = player.y + PLAYER_H * UNIT
            if vy > 0 and previous_feet <= enemy.y + 3 * UNIT:
                enemy = replace(enemy, alive=False)
                score += 100
                moved_player = replace(moved_player, vy=-3 * UNIT, on_ground=False)
            else:
                collided_with_enemy = True
        updated_enemies.append(enemy)

    if collided_with_enemy or y > MAP_HEIGHT * TILE_U:
        remaining = state.lives - 1
        return new_game(lives=remaining, score=score, frame=frame)

    remaining_coins = set(state.coins)
    for cx, cy in sorted(state.coins):
        if _overlap(x, y, PLAYER_W * UNIT, PLAYER_H * UNIT,
                    cx * TILE_U, cy * TILE_U, TILE_U, TILE_U):
            remaining_coins.remove((cx, cy))
            score += 10

    camera_px = max(0, min((MAP_WIDTH * TILE - VIEW_WIDTH),
                           x // UNIT - VIEW_WIDTH // 2))
    return State(
        frame=frame,
        player=moved_player,
        enemies=tuple(updated_enemies),
        coins=frozenset(remaining_coins),
        score=score,
        lives=state.lives,
        camera_x=camera_px * UNIT,
        won=x >= GOAL_X,
        game_over=False,
    )


def snapshot(state: State) -> dict:
    """Stable JSON-compatible state projection used by external implementations."""
    return {
        "frame": state.frame,
        "player": {
            "x": state.player.x, "y": state.player.y,
            "vx": state.player.vx, "vy": state.player.vy,
            "ground": state.player.on_ground,
            "air_jumps": state.player.air_jumps,
        },
        "enemies": [
            {"x": e.x, "y": e.y, "vx": e.vx, "alive": e.alive}
            for e in state.enemies
        ],
        "coins": [list(pos) for pos in sorted(state.coins)],
        "score": state.score, "lives": state.lives,
        "camera_x": state.camera_x,
        "won": state.won, "game_over": state.game_over,
    }
