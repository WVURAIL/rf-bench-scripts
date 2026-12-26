"""Run the scripts on made-up data and pretend instruments. No equipment is needed.

    python -m unittest discover -s tests
"""
import argparse
import contextlib
import glob
import importlib.util
import io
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
import pyvisa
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
        """Run a script and return {title: [(label, first value, points)]}. The file list comes back in reverse."""
        seen, rectangular, smith, listing = {}, skplt.plot_rectangular, skplt.plot_smith, glob.glob

        def record_rectangular(x, y, *a, **k):
            seen.setdefault(k["title"], []).append((k["label"], round(float(y[0]), 3), len(y)))
            return rectangular(x, y, *a, **k)

        def record_smith(s, *a, **k):
            seen.setdefault(k["title"], []).append((k["label"], complex(np.round(s[0], 3)), len(s)))
            with mock.patch.object(skplt, "plot_rectangular", rectangular):       # plot_smith uses it too
                return smith(s, *a, **k)

        with mock.patch.object(skplt, "plot_rectangular", record_rectangular), \
                mock.patch.object(skplt, "plot_smith", record_smith), \
                mock.patch.object(glob, "glob", lambda *a, **k: sorted(listing(*a, **k), reverse=True)):
            run(ROOT / "plotting" / script, "-dir", self.folder, *args)
        return seen

    def test_labels_follow_the_alphabetical_order_of_the_files(self):
        self.save("amp1_L", amplifier(10))
        self.save("Board2_L", amplifier(100))         # a capital letter comes no earlier
        labels = ("-label", "amp", "board")
        self.assertEqual(self.curves("logmag.py", *labels)["S21"], [("amp", 20, 101), ("board", 40, 101)])
        self.assertEqual(self.curves("smith.py", *labels)["S21 Smith"], [("amp", 10, 101), ("board", 100, 101)])
        self.assertEqual([c[0] for c in self.curves("stability.py", *labels)["Stability Factor"]],
                         ["amp mu", "amp k", "board mu", "board k"])
        for name, offset in ("amp1", 1), ("Board2", 2):
            np.save(self.folder / f"{name}_hp8970b_nf.npy", noise_table(offset))
        self.assertEqual([c[:2] for c in self.curves("noise_figure.py", *labels)["Noise Figure (0-1GHz)"]],
                         [("amp", 1.003), ("board", 2.003)])

    def test_simulated_files(self):
        self.save("amp1_L", amplifier(10))
        self.save("amp_sim", amplifier(100))
        self.save("part", amplifier(1000), "part")
        seen = self.curves("logmag.py", "-label", "measured", "simulated",
                           "-cal", "ZX60-P33ULN+", "-cal_dir", self.folder / "part")
        gains = [("measured", 20, 101), ("simulated", 40, 101), ("ZX60-P33ULN+", 60, 101)]
        for title in "S21", "S21 (400-800MHz)", "S21 (0-1GHz)":
            self.assertEqual(seen[title], gains)
        self.assertEqual([c[1] for c in seen["S11"]], [-10.458] * 3)
        self.assertIn("S21.pdf", self.plots())

    def test_stability_and_smith_plots(self):
        self.save("amp1_L", amplifier(10))
        seen = self.curves("stability.py", "-label", "amp")
        self.assertEqual(seen["Stability Factor"], [("amp mu", 1.956, 101), ("amp k", 3.872, 101)])
        seen = self.curves("smith.py", "-label", "amp", "-freq", 1, 2)
        for name, value in ("S11", 0.3), ("S12", 0.01), ("S21", 10), ("S22", 0.4j):
            self.assertEqual(seen[f"{name} Smith"], [("amp", value, 101)])
            self.assertEqual(seen[f"{name} Smith (1-2GHz)"], [("amp", value, 17)])
        self.assertLessEqual({"Stability_Factor.pdf", "S11_Smith.pdf"}, self.plots())

    def test_calibration_component(self):
        self.save("amp1_L", amplifier(10))
        self.save("part", amplifier(1000), "part")
        seen = self.curves("logmag.py", "-label", "amp", "-cal", "ZX60-P33ULN+", "-cal_dir", self.folder / "part")
        self.assertEqual(seen["S21"], [("amp", 20, 101), ("ZX60-P33ULN+", 60, 101)])
        with self.assertRaises(SystemExit):
            run(ROOT / "plotting" / "logmag.py", "-dir", self.folder, "-cal", "ZX60-P33ULN+")

    def test_gain_difference_of_two_amplifiers(self):
        self.save("a-40dBm", amplifier(10))
        self.save("b", amplifier(1))
        self.save("c-40dBm", amplifier(100))       # more gain than the first one
        seen = self.curves("logmag.py", "-label", "A", "B", "C")
        for title in "(0.4-0.8GHz)", "(0-1GHz)", "(0-6GHz)":
            self.assertEqual(seen[f"S21 Difference {title}"], [("A - C", -20, 101)])
        self.assertIn("S21_Difference_(0-6GHz).pdf", self.plots())
        printed = run(ROOT / "plotting" / "logmag.py", "-dir", self.folder)
        self.assertIn("Largest S21 difference (0-1GHz): -20.00 dB", printed)

    def test_no_gain_difference_for_different_frequencies(self):
        self.save("a-40dBm", amplifier(10))
        self.save("c-40dBm", amplifier(100)[::2])
        seen = self.curves("logmag.py")
        self.assertFalse([title for title in seen if "Difference" in title])

    def test_noise_figure(self):
        np.save(self.folder / "amp1_hp8970b_nf.npy", noise_table(0.5))
        (self.folder / "part_nf_sim.txt").write_text("freq nf\n1e7 0.3\n1e9 0.4\n")
        seen = self.curves("noise_figure.py", "-label", "amp", "-xlim", "0", "1",
                           "-cal", "ZX60-P33ULN+", "-cal_dir", self.folder)
        self.assertEqual(sorted(c[:2] for c in seen["Noise Figure"]), [("ZX60-P33ULN+ sim", 0.3), ("amp", 0.503)])
        self.assertIn("Noise_Figure.pdf", self.plots())

    def spectrum(self, name, power, freq=np.linspace(4e8, 8e8, 5), before=""):
        """Save a spectrum the way SignalVu-PC does."""
        rows = "".join(f"{p},{f:.0f}\n" for p, f in zip(power, freq))
        (self.folder / name).write_text(
            f'SignalVu-PC,Version\n\n[Traces]\n[Trace]\n{before}"Trace 1",,dBm\nNumberPoints,{len(freq)}\n'
            f"XStart,{freq[0]:.0f},Hz\nXStop,{freq[-1]:.0f},Hz\n{rows}", encoding="utf-8-sig")
        return self.folder / name

    def test_noise_source_notebook(self):
        hot = self.spectrum("on.csv", np.arange(5) - 89)
        cold = self.spectrum("off.csv", np.full(5, -90))
        script = ROOT / "plotting" / "y_factor.py"
        options = "--enr-db", 5.26, "--cold-temperature", 290
        run(script, hot, cold, *options)
        data = np.loadtxt(self.folder / "on_noise.csv", delimiter=",", skiprows=1)
        y = 10 ** (np.arange(1, 6) / 10)
        expected = 5.26 - 10 * np.log10(y - 1)
        np.testing.assert_allclose(data[:, 2], expected, atol=0.0001)
        np.testing.assert_allclose(data[:, 1], 290 * (10 ** (expected / 10) - 1), atol=0.001)
        self.assertIn("on_noise.pdf", self.plots())
        for args in [(*options, "--hot-temperature", 1000), ("--enr-db", 5.26, "--cold-temperature", 77),
                     ("--enr-db", "nan", "--cold-temperature", 290), (*options, "--save", hot.with_suffix(""))]:
            original = hot.read_bytes()
            with self.subTest(args), self.assertRaises(SystemExit) as error:
                run(script, hot, cold, *args)
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(hot.read_bytes(), original)

    def test_noise_from_two_spectra(self):
        noise = np.array([20, 50, 100, 290, 1000])      # K, of an amplifier with a different gain at each frequency
        gain = np.array([20, 21, 22, 23, 24]) - 120
        files = [self.spectrum(f"{t}K.csv", gain + 10 * np.log10(t + noise)) for t in (296, 77)]
        options = "--hot-temperature", 296, "--cold-temperature", 77
        run(ROOT / "plotting" / "y_factor.py", *files, *options)
        table = np.loadtxt(self.folder / "296K_noise.csv", delimiter=",", skiprows=1)
        np.testing.assert_allclose(table[:, 0], np.linspace(4e8, 8e8, 5))
        np.testing.assert_allclose(table[:, 1], noise, atol=1e-3)
        np.testing.assert_allclose(table[:, 2], 10 * np.log10(1 + noise / 290), atol=1e-4)
        self.assertIn("296K_noise.pdf", self.plots())

        cut = self.folder / "cut.csv"
        cut.write_text(files[0].read_text()[:-25])
        text = self.folder / "text.csv"
        text.write_text("Trace 1\n")
        other = self.spectrum("other.csv", gain, np.linspace(1e8, 2e8, 5))
        exchanged = "--hot-temperature", 77, "--cold-temperature", 296
        for case in (files[::-1], options), ((files[0], other), options), ((cut, files[1]), options), \
                ((text, files[1]), options), (files, exchanged):
            with self.subTest(case), self.assertRaises(SystemExit) as stopped:
                run(ROOT / "plotting" / "y_factor.py", *case[0], *case[1])
            self.assertTrue(stopped.exception.code)

    def test_plot_s2p(self):
        self.save("amp1", amplifier(10))
        run(ROOT / "plotting" / "plot_s2p.py", "-f", self.folder / "amp1.s2p", "-freq", 4e8, 8e8, "-db", -20, 30, "-label", "Board 7")
        self.assertIn("amp1.s2p.pdf", self.plots())
        self.assertEqual((plt.gca().get_xlim(), plt.gca().get_ylim()), ((4e8, 8e8), (-20, 30)))
        self.assertEqual({t.get_text() for t in plt.gca().get_legend().get_texts()},
                         {f"Board 7, S{m}{n}" for m in (1, 2) for n in (1, 2)})

    def test_antenna_range_plots(self):
        freq, angle = np.linspace(0.4, 1.0, 61), np.arange(0, 360, 5)
        savemat(self.folder / "horn.mat", {"frequency": freq, "S11": np.full(freq.size, 0.2 + 0.1j), "degree": angle,
                                           "S21": 1 + 0.5 * np.cos(np.radians(angle))[:, None] * np.ones(freq.size)})
        with contextlib.chdir(self.folder):
            run(ROOT / "plotting" / "antenna_range.py", self.folder / "horn")
        self.assertLessEqual({"horn_s11_plot.pdf", "horn_s11_plot_zoom.pdf", "horn_s11_smith.pdf"}, self.plots())
        self.assertEqual(len([p for p in self.plots() if "s21_pattern" in p]), 2)


class PretendAnalyzer:
    """Answers the two-port script with a different value for each S-parameter."""
    POINTS = np.arange(1, 6)        # another value at each point, so that a lost or moved point is noticed
    VALUES = {"S11": (0.1 + 0.2j) * POINTS, "S12": (0.01 + 0.02j) * POINTS, "S21": (5 + 6j) * POINTS, "S22": (0.3 + 0.4j) * POINTS}

    def __init__(self):
        self.commands = []

    def write(self, command):
        self.commands.append(command)
        if ":DEFine " in command:
            self.parameter = command.split()[-1]
        if ":FORMat " in command:
            self.format = command.split()[-1]

    def query(self, command):
        self.commands.append(command)
        if command != "CALCulate:DATA:FDaTa?":
            return "HIGH\n"
        value = self.VALUES[self.parameter]
        numbers = {"MLOGarithmic": 20 * np.log10(abs(value)), "REAL": value.real, "IMAG": value.imag}[self.format]
        return ",".join(f"{number:.6E}" for number in numbers) + "\n"

    def read(self):
        return "1"


class KeysightTests(InTemporaryFolder):
    SCRIPT = KEYSIGHT / "measure_two_port_s_parameters.py"

    def measure(self, answers, *options):
        """Run the script, and return the analyzer and what was opened."""
        analyzer, opened, answers = PretendAnalyzer(), [], iter(answers)

        def manager(*library):
            opened.append(library)
            return types.SimpleNamespace(list_resources=lambda: ("USB0::pretend",),
                                         open_resource=lambda name: opened.append(name) or analyzer)

        with mock.patch.object(pyvisa, "ResourceManager", manager), \
                mock.patch("time.sleep"), mock.patch("builtins.input", lambda prompt="": next(answers)):
            run(self.SCRIPT, *options)
        self.assertEqual(list(answers), [])
        return analyzer, opened

    def saved(self):
        return {p.relative_to(self.folder).as_posix() for p in self.folder.rglob("*") if p.is_file()}

    def test_two_port_results_go_in_the_right_places(self):
        analyzer, opened = self.measure(["y", "LNA7", "", "1", "y", "LNA8", "", "0"], "--folder", self.folder,
                                        "--start", 4e8, "--stop", 8e8)
        self.assertEqual(opened, [(), "USB0::pretend"] * 2)
        self.assertIn("SENSe:FREQuency:STARt 400000000.0", analyzer.commands)
        self.assertIn("SOURce:POWer:ALC:MODE LOW", analyzer.commands)
        self.assertEqual(self.saved(), {"Touchstone_Files/LNA7.s2p", "Touchstone_Files/LNA8.s2p"})
        result = rf.Network(str(self.folder / "Touchstone_Files" / "LNA7.s2p"))
        v = analyzer.VALUES
        np.testing.assert_allclose(result.s, np.transpose([[v["S11"], v["S12"]], [v["S21"], v["S22"]]], (2, 0, 1)))
        np.testing.assert_allclose(result.f[[0, -1]], [4e8, 8e8])

    def test_a_serial_number_that_cannot_be_a_file_name_is_asked_for_again(self):
        self.measure(["y", "", "a/b", "a\\b", " LNA7 ", "", "0"], "--folder", self.folder)
        self.assertEqual(self.saved(), {"Touchstone_Files/LNA7.s2p"})

    def test_defaults(self):
        # On Windows the bench default is an absolute path, even after chdir.
        # Check it before redirecting this mock run to the temporary folder.
        parse = argparse.ArgumentParser.parse_args

        def use_temporary_folder(parser, *args, **kwargs):
            options = parse(parser, *args, **kwargs)
            self.assertEqual(options.folder, "C:\\Users\\RadioLab\\Desktop\\Testing\\")
            options.folder = str(self.folder)
            return options

        with mock.patch.object(argparse.ArgumentParser, "parse_args", use_temporary_folder):
            analyzer, _ = self.measure(["y", "LNA7", "", "0"])
        self.assertLessEqual({"SENSe:FREQuency:STARt 10000000.0", "SENSe:FREQuency:STOp 2000000000.0"}, set(analyzer.commands))
        self.assertEqual(self.saved(), {"Touchstone_Files/LNA7.s2p"})

    def test_nothing_is_opened_without_a_yes(self):
        self.assertEqual(self.measure(["n", "1", "n", "0"], "--folder", self.folder)[1], [])
        self.assertEqual(self.saved(), set())

    def test_plots_and_the_choice_of_library_and_analyzer(self):
        with mock.patch.object(plt, "close"):       # keep the plots, to look at them here
            analyzer, opened = self.measure(["y", "LNA7", "", "0"], "--folder", self.folder, "--plot",
                                            "--visa-library", "visa64.dll", "--address", "TCPIP0::other")
        self.assertEqual(opened, [("visa64.dll",), "TCPIP0::other"])
        names = "S11", "S12", "S21", "S22"
        self.assertEqual(self.saved(), {"Touchstone_Files/LNA7.s2p"} | {f"S_Plots/{name}_LNA7.png" for name in names})
        for number, name in enumerate(names, 1):
            axis = plt.figure(number).gca()
            self.assertEqual((axis.get_title(), axis.get_xlabel(), axis.get_ylabel()), (f"{name}_LNA7", "MHz", "dB"))
            np.testing.assert_allclose(axis.get_lines()[0].get_ydata(), 20 * np.log10(abs(analyzer.VALUES[name])), rtol=1e-6)

    def test_commands_and_manual_power(self):
        """The commands go out in this order, and a manual power is sent without a question."""
        spec = importlib.util.spec_from_file_location("two_port", self.SCRIPT)
        two_port = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(two_port)
        for power in -12, -15:
            two_port.VNA = analyzer = PretendAnalyzer()
            with self.subTest(power=power), mock.patch("time.sleep"), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch("builtins.input", side_effect=AssertionError("the script asked a question")):
                magnitude, raw = two_port.measure_s_parameter("S21", "TEST", 1e6, 2e9, "MAN", nominal_power=power)
                two_port.set_power_mode("HIGH")
                self.assertEqual(analyzer.commands, [
                    "SENSe:FREQuency:STARt 1000000.0",
                    "SENSe:FREQuency:STOp 2000000000.0",
                    "SOURce:POWer:ALC:MODE?",
                    "SOURce:POWer:ALC:MODE MAN",
                    "SOURce:POWer:ALC:MODE?",
                    f"SOURce:POWer {power}",
                    ":CALCulate:PARameter1:DEFine S21",
                    ":CALCulate:SELected:FORMat MLOGarithmic",
                    ":DISPlay:WINDow:TRACe:Y:SCALe:AUTO",
                    "CALCulate:DATA:FDaTa?",
                    ":CALCulate:SELected:FORMat REAL",
                    "CALCulate:DATA:FDaTa?",
                    ":CALCulate:SELected:FORMat IMAG",
                    "CALCulate:DATA:FDaTa?",
                    "SOURce:POWer:ALC:MODE HIGH",
                    "SOURce:POWer:ALC:MODE?"])
                np.testing.assert_allclose(magnitude, 20 * np.log10(abs(analyzer.VALUES["S21"])), rtol=1e-6)
                np.testing.assert_allclose(raw, analyzer.VALUES["S21"])


class CopyFilesTests(InTemporaryFolder):
    FILES = {"LNA7.s2p": b"! Keysight\r\n# Hz S RI R 50\r\n" + bytes(range(256)) * 200, r"[USBDISK]:\May\ANT1.s1p": b"#1"}

    def copy(self, *args):
        errors, opened = [], []

        def answer(command):
            if command == "SYSTem:ERRor?":
                return (errors.pop() if errors else '+0,"No error"') + "\n"
            return "[INTERNAL]:,LNA7.s2p\n" if command == "MMEMory:CATalog?" else "Keysight Technologies,N9914A\n"

        def block(command, datatype, container):
            name = command.removeprefix('MMEMory:DATA? "').removesuffix('"')
            if name not in self.FILES:
                errors.append('-256,"File name not found"')
                raise pyvisa.errors.VisaIOError(pyvisa.constants.StatusCode.error_timeout)
            length = str(len(self.FILES[name]))
            return pyvisa.util.from_ieee_block(f"#{len(length)}{length}".encode() + self.FILES[name] + b"\n", datatype, container=container)

        def manager(library):
            return types.SimpleNamespace(list_resources=lambda: ("USB0::pretend",), open_resource=lambda address: opened.append(address) or
                                         types.SimpleNamespace(query=answer, query_binary_values=block, write=lambda command: None))

        with mock.patch.object(pyvisa, "ResourceManager", manager):
            return run(KEYSIGHT / "copy_files.py", "--folder", self.folder / "copies", *args), opened

    def test_copies_are_exact(self):
        printed, opened = self.copy("--address", "TCPIP0::192.168.1.1::inst0::INSTR", *self.FILES)
        self.assertEqual(opened, ["TCPIP0::192.168.1.1::inst0::INSTR"])
        self.assertEqual({p.name: p.read_bytes() for p in (self.folder / "copies").iterdir()},
                         {"LNA7.s2p": self.FILES["LNA7.s2p"], "ANT1.s1p": b"#1"})

    def test_list_missing_and_existing_files(self):
        printed, opened = self.copy()
        self.assertEqual(opened, ["USB0::pretend"])
        self.assertIn("LNA7.s2p", printed)
        with self.assertRaisesRegex(SystemExit, "File name not found"):
            self.copy("LNA8.s2p")
        self.copy("LNA7.s2p")
        with self.assertRaisesRegex(SystemExit, "exists already"):
            self.copy("LNA7.s2p")


class NoiseFigureMeterTests(InTemporaryFolder):
    def test_sweep_through_a_pretend_converter(self):
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        commands, places = [], []

        def connect(s, place):
            places.append(place)
            return real(s, server.getsockname())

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
        with mock.patch.object(socket.socket, "connect", connect, create=True):
            run(ROOT / "instruments" / "hp8970a.py", self.folder / "amp.npy", "--start", 3e7, "--stop", 3e7, "--address", 9)
        self.assertEqual(places, [("10.10.10.137", 1234)])
        np.testing.assert_allclose(np.load(self.folder / "amp.npy"), [[3e7, 20, 1.5]])
        self.assertIn("++addr 9", commands)
        self.assertIn("FR30000000.0HZ", commands)


if __name__ == "__main__":
    unittest.main()
