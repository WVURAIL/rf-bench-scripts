"""Run the scripts on made-up data and pretend instruments. No equipment is needed.

    python -m unittest discover -s tests
"""
import contextlib
import glob
import io
import os
import pathlib
import runpy
import socket
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import skrf as rf
import skrf.plotting as skplt
from scipy.io import savemat

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEYSIGHT = ROOT / "instruments" / "keysight_vna"
FREQ = np.linspace(2e6, 6e9, 101)


def amplifier(gain):
    s = np.zeros((FREQ.size, 2, 2), complex)
    s[:, 0, 0], s[:, 1, 1], s[:, 0, 1], s[:, 1, 0] = 0.3, 0.4j, 0.01, gain
    return rf.Network(f=FREQ, f_unit="hz", s=s, z0=50)


def noise_table(offset):
    freq = np.arange(10e6, 1.5e9, 50e6)
    return np.column_stack([freq, np.full(freq.size, 20.0), offset + freq / 3e9])


def run(script, *args):
    """Run a script as its own program and return what it printed."""
    out = io.StringIO()
    with mock.patch.object(sys, "argv", [str(script), *map(str, args)]), \
            mock.patch.object(sys, "path", [str(pathlib.Path(script).parent), *sys.path]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        runpy.run_path(str(script), run_name="__main__")
    return out.getvalue()


class InTemporaryFolder(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.addCleanup(plt.close, "all")
        self.folder = pathlib.Path(holder.name)

    def save(self, name, network, folder=""):
        (self.folder / folder).mkdir(exist_ok=True)
        network.write_touchstone(name, dir=str(self.folder / folder))

    def plots(self):
        return {p.name for p in self.folder.iterdir() if p.suffix in (".pdf", ".jpeg")}


class PlottingTests(InTemporaryFolder):
    def curves(self, script, *args):
        """Run a script and return {title: {label: first value}}. The file list comes back in reverse."""
        seen, real, listing = {}, skplt.plot_rectangular, glob.glob

        def record(x, y, *a, **k):
            seen.setdefault(k["title"], {})[k["label"]] = float(np.real(y[0]))
            return real(x, y, *a, **k)

        with mock.patch.object(skplt, "plot_rectangular", record), \
                mock.patch.object(glob, "glob", lambda *a, **k: sorted(listing(*a, **k), reverse=True)):
            run(ROOT / "plotting" / script, "-dir", self.folder, *args)
        return seen

    def test_labels_follow_the_alphabetical_order_of_the_files(self):
        self.save("amp1_L", amplifier(10))
        self.save("amp2_L", amplifier(100))
        gains = self.curves("logmag.py", "-label", "first", "second")["S21"]
        self.assertAlmostEqual(gains["first"], 20, places=3)
        self.assertAlmostEqual(gains["second"], 40, places=3)
        self.assertIn("S21.pdf", self.plots())

    def test_stability_and_smith_plots(self):
        self.save("amp1_L", amplifier(10))
        run(ROOT / "plotting" / "stability.py", "-dir", self.folder)
        run(ROOT / "plotting" / "smith.py", "-dir", self.folder)
        self.assertLessEqual({"Stability_Factor.pdf", "S11_Smith.pdf"}, self.plots())

    def test_calibration_component(self):
        self.save("amp1_L", amplifier(10))
        self.save("part", amplifier(1000), "part")
        gains = self.curves("logmag.py", "-label", "amp", "-cal", "ZX60-P33ULN+", "-cal_dir", self.folder / "part")
        self.assertAlmostEqual(gains["S21"]["ZX60-P33ULN+"], 60, places=3)
        with self.assertRaises(SystemExit):
            run(ROOT / "plotting" / "logmag.py", "-dir", self.folder, "-cal", "ZX60-P33ULN+")

    def test_noise_figure(self):
        np.save(self.folder / "amp1_hp8970b_nf.npy", noise_table(0.5))
        (self.folder / "part_nf_sim.txt").write_text("freq nf\n1e7 0.3\n1e9 0.4\n")
        seen = self.curves("noise_figure.py", "-label", "amp", "-xlim", "0", "1",
                           "-cal", "ZX60-P33ULN+", "-cal_dir", self.folder)
        self.assertAlmostEqual(seen["Noise Figure"]["amp"], 0.5 + 1e7 / 3e9)
        self.assertAlmostEqual(seen["Noise Figure"]["ZX60-P33ULN+ sim"], 0.3)
        self.assertIn("Noise_Figure.pdf", self.plots())

    def test_plot_s2p(self):
        self.save("amp1", amplifier(10))
        run(ROOT / "plotting" / "plot_s2p.py", "-f", self.folder / "amp1.s2p", "-freq", 4e8, 8e8)
        self.assertIn("amp1.s2p.pdf", self.plots())

    def test_antenna_range_plots(self):
        freq, angle = np.linspace(0.4, 1.0, 61), np.arange(0, 360, 5)
        savemat(self.folder / "horn.mat", {"frequency": freq, "S11": np.full(freq.size, 0.2 + 0.1j), "degree": angle,
                                           "S21": 1 + 0.5 * np.cos(np.radians(angle))[:, None] * np.ones(freq.size)})
        with contextlib.chdir(self.folder):
            run(ROOT / "plotting" / "antpy.py", self.folder / "horn")


class PretendAnalyzer:
    """Answers the two-port and one-port scripts with a different value for each S-parameter."""
    VALUES = {"S11": 0.1 + 0.2j, "S12": 0.01 + 0.02j, "S21": 5 + 6j, "S22": 0.3 + 0.4j}

    def __init__(self):
        self.writes = []

    def write(self, command):
        self.writes.append(command)
        if ":DEFine " in command:
            self.parameter = command.split()[-1]
        if ":FORMat " in command:
            self.format = command.split()[-1]

    def query(self, command):
        if command != "CALCulate:DATA:FDaTa?":
            return "HIGH\n"
        value = self.VALUES[self.parameter]
        number = {"MLOGarithmic": 20 * np.log10(abs(value)), "REAL": value.real, "IMAG": value.imag}[self.format]
        return ",".join([f"{number:.6E}"] * 5) + "\n"

    def read(self):
        return "1"


class KeysightTests(InTemporaryFolder):
    def measure(self, script, answers, *options):
        analyzer, libraries = PretendAnalyzer(), []

        def manager(*library):
            libraries.append(library)
            return types.SimpleNamespace(list_resources=lambda: ("USB0::pretend",), open_resource=lambda name: analyzer)

        answers = iter(answers)
        sys.modules.pop("vna_control", None)
        self.addCleanup(sys.modules.pop, "vna_control", None)
        with mock.patch.dict(sys.modules, {"pyvisa": types.SimpleNamespace(ResourceManager=manager)}), \
                mock.patch("time.sleep"), mock.patch("builtins.input", lambda prompt="": next(answers)):
            run(KEYSIGHT / script, "--folder", self.folder, *options)
        return analyzer, libraries

    def test_two_port_results_go_in_the_right_places(self):
        analyzer, libraries = self.measure("measure_two_port_s_paramters.py", ["y", "LNA7", "", "0"], "--start", 4e8, "--stop", 8e8)
        self.assertEqual(libraries, [()])
        self.assertIn("SENSe:FREQuency:STARt 400000000.0", analyzer.writes)
        result = rf.Network(str(self.folder / "Touchstone_Files" / "LNA7.s2p"))
        v = analyzer.VALUES
        np.testing.assert_allclose(result.s[2], [[v["S11"], v["S12"]], [v["S21"], v["S22"]]])
        np.testing.assert_allclose(result.f[[0, -1]], [4e8, 8e8])

    def test_antenna_results_for_both_ports(self):
        analyzer, libraries = self.measure("measure_s11.py", ["y", "ANT1", "", "", "0"], "--visa-library", "visa64.dll")
        self.assertEqual(libraries, [("visa64.dll",)])
        for port in ("ANT1_P1", "ANT1_P2"):
            result = rf.Network(str(self.folder / "Touchstone_Files" / f"{port}.s1p"))
            np.testing.assert_allclose(result.s[:, 0, 0], analyzer.VALUES["S11"])
            self.assertTrue((self.folder / "Smith_Charts" / f"{port}.jpg").exists())


class NoiseFigureMeterTests(InTemporaryFolder):
    def test_sweep_through_a_pretend_converter(self):
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        commands = []

        def answer():
            connection, _ = server.accept()
            with connection:
                pending = b""
                while chunk := connection.recv(1024):
                    *lines, pending = (pending + chunk).split(b"\r")
                    commands.extend(line.decode() for line in lines)
                    connection.sendall(b"3.0E+07,2.0E+01,1.5E+00\r\n" * lines.count(b"++read eoi"))

        threading.Thread(target=answer, daemon=True).start()
        real = socket.socket.connect
        with mock.patch.object(socket.socket, "connect", lambda s, place: real(s, server.getsockname()), create=True):
            run(ROOT / "instruments" / "hp8970a.py", self.folder / "amp.npy", "--start", 3e7, "--stop", 3e7, "--address", 9)
        np.testing.assert_allclose(np.load(self.folder / "amp.npy"), [[3e7, 20, 1.5]])
        self.assertIn("++addr 9", commands)
        self.assertIn("FR30000000.0HZ", commands)


if __name__ == "__main__":
    unittest.main()
