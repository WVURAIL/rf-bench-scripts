"""Offline regressions for the 2019 LNA plots and the hot/cold noise-source calculation."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from plotting import plot_lna_set as lna
from plotting import y_factor


# Touchstone orders its two-port data as 11, 21, 12, 22.
S2P = (b"# MHz S DB R 50\r\n"
       b"400 -10 0  20 0  -40 0  -12 0\r\n"
       b"500 -14 0  21 0  -41 0  -13 0\r\n")


def block(data):
    length = str(len(data)).encode()
    return b"#" + str(len(length)).encode() + length + data + b"\n"


class LnaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.prefix = self.folder / "run1"
        self.output = self.folder / "plots"
        for suffix in ("13L", "13H", "23L", "23H"):
            payload = S2P if suffix.endswith("L") else block(S2P)
            (self.folder / f"run1_{suffix}.S2P").write_bytes(payload)

    def test_curves_and_jpegs(self):
        from unittest.mock import patch
        seen = []

        def capture(*args):
            fig = original(*args)
            lines = fig.axes[0].lines
            seen.append([line.get_label() for line in lines])
            expected = {"S11": [-10, -14], "S21": [20, 21], "S12": [-40, -41], "S22": [-12, -13]}
            for line in lines:
                np.testing.assert_allclose(line.get_xdata(), [400, 500])
                np.testing.assert_allclose(line.get_ydata(), expected[line.get_label()])
            return fig

        original = lna.plot
        with patch.object(lna, "plot", side_effect=capture):
            lna.plot_set(self.prefix, self.output, dpi=60)
        all_four = ["S11", "S21", "S12", "S22"]
        self.assertEqual(seen, [["S21"], all_four] * 2 + [["S11", "S12", "S22"], all_four] * 2)
        names = {f"run1_{suffix}{tag}.jpg" for suffix in ("13L", "23L", "13H", "23H") for tag in ("", "A")}
        self.assertEqual({p.name for p in self.output.iterdir()}, names)
        for name in names:
            self.assertTrue((self.output / name).read_bytes().startswith(b"\xff\xd8"))
        self.assertEqual((self.folder / "run1_23H.S2P").read_bytes(), block(S2P))

    def test_invalid_block(self):
        for data in (b"#0", b"#2a1", b"#5123", block(S2P)[:-5], block(S2P) + b"extra"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                lna.touchstone_bytes(data)

    def test_incomplete_run(self):
        with self.assertRaisesRegex(ValueError, "missing_13L"):
            lna.plot_set(self.folder / "missing", self.output)
        self.assertFalse(self.output.exists())

    def test_bad_last_input(self):
        (self.folder / "run1_23H.S2P").write_bytes(block(S2P)[:-8])
        with self.assertRaisesRegex(ValueError, "23H"):
            lna.plot_set(self.prefix, self.output)
        self.assertFalse(self.output.exists())

    def test_existing_last_plot(self):
        self.output.mkdir()
        existing = self.output / "run1_23HA.jpg"
        existing.write_bytes(b"keep me")
        with self.assertRaises(FileExistsError):
            lna.plot_set(self.prefix, self.output)
        self.assertEqual(list(self.output.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b"keep me")

    def test_noise_source_enr(self):
        # At 290 K the ENR form is NF = ENR - 10 log10(Y - 1).
        enr_db = 5.26
        hot = 290 * (1 + 10 ** (enr_db / 10))
        y_db = np.array([2., 3., 4.])
        temp = y_factor.noise_temperature(y_db, np.zeros(3), hot, 290)
        expected = enr_db - 10 * np.log10(10 ** (y_db / 10) - 1)
        np.testing.assert_allclose(y_factor.noise_figure(temp), expected)


if __name__ == "__main__":
    unittest.main()
