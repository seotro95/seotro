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
