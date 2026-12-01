"""Independent executable acceptance seeds; no HDL assumptions."""

import unittest
from dataclasses import replace

from game.oracle import (
    Controls, ENEMY_H, GRAVITY, GROUND_ROW, INITIAL_COINS,
    JUMP_SPEED, MAP_WIDTH, PLAYER_H, RUN_SPEED, TILE_U, UNIT,
    _collides, new_game, snapshot, step,
)


class OracleTests(unittest.TestCase):
    def test_idle_on_floor_remains_stable(self):
        s = new_game()
        for _ in range(60):
            s = step(s, Controls())
        self.assertEqual(s.player.x, 2 * TILE_U)
        self.assertEqual(s.player.y, GROUND_ROW * TILE_U - PLAYER_H * UNIT)
        self.assertTrue(s.player.on_ground)
        self.assertEqual(s.lives, 3)

    def test_jump_has_gravity_and_single_air_jump(self):
        s0 = new_game()
        s1 = step(s0, Controls(jump=True))
        self.assertEqual(s1.player.vy, JUMP_SPEED + GRAVITY)
        self.assertLess(s1.player.y, s0.player.y)
        self.assertFalse(s1.player.on_ground)
        # jump held: the one air jump is consumed immediately
        s2 = step(s1, Controls(jump=True))
        self.assertEqual(s2.player.vy, JUMP_SPEED + GRAVITY)
        self.assertEqual(s2.player.air_jumps, 0)
        # third press while airborne: gravity only
        s3 = step(s2, Controls(jump=True))
        self.assertEqual(s3.player.vy, s2.player.vy + GRAVITY)

    def test_opposite_directions_cancel(self):
        s = step(new_game(), Controls(left=True, right=True))
        self.assertEqual(s.player.x, 2 * TILE_U)

    def test_left_world_boundary(self):
        s = new_game()
        for _ in range(60):
            s = step(s, Controls(left=True))
        self.assertEqual(s.player.x, 0)
        self.assertFalse(s.game_over)

    def test_coin_collection(self):
        s0 = new_game()
        self.assertIn((6, 12), s0.coins)
        p = replace(s0.player, x=6 * TILE_U)
        s = step(replace(s0, player=p), Controls())
        self.assertEqual(s.score, 10)
        self.assertNotIn((6, 12), s.coins)

    def test_stomp_enemy(self):
        s0 = new_game()
        e = s0.enemies[0]
        p = replace(s0.player, x=e.x,
                    y=e.y - PLAYER_H * UNIT - UNIT,
                    vy=2 * UNIT, on_ground=False)
        s = step(replace(s0, player=p), Controls())
        self.assertFalse(s.enemies[0].alive)
        self.assertEqual(s.score, 100)
        self.assertLess(s.player.vy, 0)

    def test_touch_enemy_loses_life(self):
        s0 = new_game()
        e = s0.enemies[0]
        p = replace(s0.player, x=e.x, y=e.y, on_ground=True)
        s = step(replace(s0, player=p), Controls())
        self.assertEqual(s.lives, 2)
        self.assertEqual(s.player.x, 2 * TILE_U)

    def test_pit_loses_life(self):
        s0 = new_game()
        p = replace(s0.player, x=19 * TILE_U, y=10 * TILE_U,
                    vy=0, on_ground=False)
        s = replace(s0, player=p)
        for _ in range(70):
            s = step(s, Controls())
            if s.lives < 3:
                break
        self.assertEqual(s.lives, 2)

    def test_goal_is_reachable_as_a_state(self):
        s0 = new_game()
        p = replace(s0.player, x=45 * TILE_U, y=GROUND_ROW * TILE_U - PLAYER_H * UNIT)
        s = step(replace(s0, player=p), Controls())
        self.assertTrue(s.won)
        self.assertEqual(step(s, Controls(right=True)), s)

    def test_repeated_inputs_are_deterministic(self):
        inputs = [Controls(right=i < 15, jump=6 <= i < 10) for i in range(70)]
        def run():
            s = new_game()
            for inp in inputs:
                s = step(s, inp)
            return snapshot(s)
        self.assertEqual(run(), run())

    def test_fixed_point_rect_collision(self):
        self.assertTrue(_collides(0, 13 * TILE_U, UNIT, UNIT))
        self.assertFalse(_collides(19 * TILE_U, 13 * TILE_U, UNIT, UNIT))

    def test_initial_state_contains_distinct_game_features(self):
        s = new_game()
        self.assertTrue(INITIAL_COINS)
        self.assertGreaterEqual(len(s.enemies), 1)
        self.assertGreater(MAP_WIDTH * 16, 320)
        self.assertEqual(RUN_SPEED, 3 * UNIT)


if __name__ == "__main__":
    unittest.main()
