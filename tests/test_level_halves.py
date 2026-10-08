"""Headless regressions: python -m unittest discover -s tests -v (requires pygame)."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

import random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame
import neon_reversal_level1 as first
import neon_reversal_level1_second_half as second

HALVES = ((first, first.NeonReversalLevelHalf, 0, 40000),
          (second, second.NeonReversalLevelSecondHalf, 40000, 80000))


class LevelRegressionTests(unittest.TestCase):
    def tearDown(self):
        pygame.quit()

    def test_every_authored_entry_is_expanded(self):
        for module, _, _, _ in HALVES:
            with self.subTest(module=module.__name__):
                level = SimpleNamespace(platform_y=560, obstacles=[], coins=[], branch_windows=[])
                module.apply_pattern_script(level, random.Random(23))
                entries = [entry for entry in module.LEVEL1_PATTERN_SCRIPT if 0 <= entry[1] < 40000]
                self.assertEqual([o.x for o in level.obstacles], [e[1] for e in entries])
                self.assertEqual(len(level.branch_windows), sum(e[6] != 'none' for e in entries))
                self.assertGreater(len(level.coins), 0)
                self.assertTrue(all(o.speed_x < 0 for o in level.obstacles if not o.stationary))

    def test_script_skips_out_of_range_and_clamps_branches(self):
        script = [(1, -1, 'cube', 40, 120, 140, 'none'),
                  (2, 40000, 'cube', 40, 120, 140, 'none'),
                  (3, 39990, 'cube', 40, 120, 140, 'upper'),
                  (4, 1000, 'invert', 40, 120, 140, 'lower'),
                  (5, 2000, 'arrow', 40, 120, 140, 'none')]
        for module, _, _, _ in HALVES:
            with self.subTest(module=module.__name__), patch.object(module, 'LEVEL1_PATTERN_SCRIPT', script):
                level = SimpleNamespace(platform_y=560, obstacles=[], coins=[], branch_windows=[])
                module.apply_pattern_script(level, random.Random(23))
                self.assertEqual([o.x for o in level.obstacles], [39990, 1000, 2000])
                self.assertEqual(level.branch_windows[0], (39990, 40000, 340))
                self.assertEqual([o.kind for o in level.obstacles], ['spike', 'ceiling_spike', 'arrow_hazard'])

    def test_modes_cover_both_halves_without_gaps(self):
        for module, cls, start, end in HALVES:
            with self.subTest(module=module.__name__):
                level = cls()
                self.assertEqual(level.mode_segments[0][0], start)
                self.assertEqual(level.mode_segments[-1][1], end)
                for i, (a, b, mode, sign) in enumerate(level.mode_segments):
                    if i:
                        self.assertEqual(level.mode_segments[i - 1][1], a)
                    for x in (a, (a + b) / 2, b - 0.001):
                        self.assertEqual(level.mode_for_progress(x), (mode, sign))

    def test_content_in_world_coordinates_and_every_segment(self):
        for module, cls, start, end in HALVES:
            with self.subTest(module=module.__name__):
                level = cls()
                self.assertGreater(len(level.obstacles), 2100)
                self.assertTrue(all(start <= o.x < end for o in level.obstacles))
                self.assertTrue(all(start <= a < b <= end for a, b, _ in level.branch_windows))
                self.assertTrue(all(start <= c.x < end for c in level.coins))
                for a, b, _, _ in level.mode_segments:
                    self.assertTrue(any(a <= o.x < b for o in level.obstacles))
                for o in level.obstacles:
                    if o.kind == 'spike':
                        self.assertEqual(o.y + o.h, level.platform_y)
        level = second.NeonReversalLevelSecondHalf()
        self.assertEqual([c.x for c in level.coins], [46800, 61200, 75400])
        self.assertTrue(any(o.x == 40418 for o in level.obstacles))
        self.assertTrue(any(o.x == 76000 for o in level.obstacles))
        self.assertTrue(any(a == 43400 and b == 45100 for a, b, _ in level.branch_windows))

    def test_game_start_reset_render_and_boundary_frames(self):
        for module, _, start, end in HALVES:
            with self.subTest(module=module.__name__):
                game = module.Game()
                self.assertEqual(game.progress, start)
                self.assertEqual(game.scroll_x, start)
                self.assertEqual(game.world_to_screen_x(start), game.player.rect.x)
                game.update_mode_and_gravity()
                game.player.update(False)
                game.update_world()
                game.collisions()
                self.assertFalse(game.player.dead)
                self.assertEqual(game.progress, game.scroll_x)
                for a, b, mode, sign in game.level.mode_segments:
                    for progress in (a, b - 0.01):
                        game.progress = game.scroll_x = progress
                        game.update_mode_and_gravity()
                        self.assertEqual(game.player.mode, mode)
                        self.assertEqual(game.player.gravity > 0, sign > 0)
                        game.draw_neon_bg()
                        game.draw_platforms()
                        game.draw_entities()
                        game.draw_hud()
                        game.update_world()
                        self.assertEqual(game.progress, game.scroll_x)
                game.progress = game.scroll_x = end
                game.draw_state_overlay()
                game.reset()
                self.assertEqual((game.progress, game.scroll_x, game.coins_collected), (start, start, 0))
                self.assertFalse(any(c.collected for c in game.level.coins))

    def test_world_hazards_collide_and_coins_are_collectible(self):
        for module, _, start, _ in HALVES:
            with self.subTest(module=module.__name__):
                game = module.Game()
                obstacle = game.level.obstacles[0]
                game.scroll_x = game.progress = obstacle.x
                game.player.rect.y = int(obstacle.y)
                game.collisions()
                self.assertTrue(game.player.dead)
                game.player.dead = False
                game.level.obstacles = []
                for coin in game.level.coins:
                    game.scroll_x = game.progress = coin.x
                    game.player.rect.centery = int(coin.y)
                    game.collisions()
                    self.assertTrue(coin.collected)
                self.assertEqual(game.coins_collected, len(game.level.coins))
                game.collisions()
                self.assertEqual(game.coins_collected, len(game.level.coins))


if __name__ == '__main__':
    unittest.main()
