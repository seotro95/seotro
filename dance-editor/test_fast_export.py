"""Regression checks for the repeated-picture edit list, without any media."""
import math
import unittest

from montage import title_segments


class TitleSegments(unittest.TestCase):
    def test_phase_and_transition(self):
        for span in range(2, 25):
            for period in (30, 60, 90, 120):
                length = 3784.21
                step = math.gcd(span, period)
                slots = span // step
                cursor = 0
                for start, size in title_segments(span, period, length):
                    self.assertGreater(size, 0)
                    self.assertLessEqual(start + size, 2 * (span + slots))
                    for pos in range(start, start + size):
                        phase, local = divmod(cursor, period)
                        if local == 0 and cursor:
                            self.assertGreaterEqual(pos, 2 * span)
                            direction, offset = divmod(pos - 2 * span, slots)
                            self.assertEqual(direction, 1 - phase % 2)
                            self.assertEqual(offset * step, cursor % span)
                        else:
                            self.assertEqual(divmod(pos, span), (phase % 2, cursor % span))
                        cursor += 1
                self.assertEqual(cursor, math.ceil(length))

    def test_two_clips_with_one_second_trim(self):
        entries = list(title_segments(18, 60, 3784))
        self.assertEqual(max(start + size for start, size in entries), 42)
        self.assertEqual(entries[:5], [(0, 18), (0, 18), (0, 18), (0, 6), (37, 1)])


class CacheKey(unittest.TestCase):
    def test_ignore_music_but_invalidate_visual_changes(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from montage import reel_signature

        with TemporaryDirectory() as temp:
            root = Path(temp)
            def key(length=2000, fps=24):
                script = f"[0:v]trim=end_frame={length},setpts=N/({fps}*TB)[base]"
                return reel_signature(root, [], [script], fps, "2K", False, 42, None)
            (root / "title.txt").write_text("A")
            (root / "clip-0001.mp4").write_bytes(b"first")
            original = key()
            (root / "tracks.m4a").write_bytes(b"other playlist")
            self.assertEqual(key(4000), original)
            self.assertNotEqual(key(fps=15), original)
            (root / "title.txt").write_text("B")
            self.assertNotEqual(key(), original)
            (root / "title.txt").write_text("A")
            (root / "clip-0001.mp4").write_bytes(b"other")
            self.assertNotEqual(key(), original)
