import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np
from counter import count, export, analyze


class TestCounter(unittest.TestCase):
    def test_travel(self):
        x = np.arange(-66, 67)
        for direction in (-1, 1):
            phase = np.arange(600)[:, None] / 20 + .3
            a = 130 + 30 * np.cos(2 * np.pi * (x / 40 - direction * phase))
            frames, _ = count(a)
            self.assertEqual(len(frames), 30)
            self.assertTrue(np.all(abs(np.diff(frames)-20) <= 1))

    def test_dark(self):
        frames, notes = count(np.zeros((90, 133)))
        self.assertEqual(len(frames), 0)
        self.assertTrue(notes)

    def test_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'output.csv'
            export(dict(fixed=[1], tracked=[], n=2, center=(5, 9), points=[(5, 9)]*2,
                        fps=25, angle=0, notes=[('A', []), ('B', [])]), path)
            with path.open(encoding='utf-8-sig') as file:
                rows = list(csv.reader(file))
            self.assertEqual(rows[1][4], '0.04')
            self.assertEqual(rows[2][1], '0')

    def test_bad_file(self):
        with self.assertRaises(ValueError):
            analyze('does-not-exist.mp4', (200, 200))

