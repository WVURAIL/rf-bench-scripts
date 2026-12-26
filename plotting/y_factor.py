"""Noise temperature and noise figure of an amplifier or receiver, by the Y-factor method.

Connect a hot source to the input and save the spectrum of the noise at the output. Do the
same with a cold source and the same settings of the spectrum analyzer. The sources can be
two loads at known temperatures, or a noise source that is first on and then off.

The files are spectra in dBm, exported as .csv from Tektronix SignalVu-PC, the program for the
RSA306B. Trace 1 is used. The result includes the noise of the analyzer itself, which matters
when the gain in front of it is low.
"""
import argparse
import csv
import math
import pathlib

import matplotlib.pyplot as plt
import numpy as np

T0 = 290    # K. By definition, a noise figure is for a source at this temperature


def read_spectrum(filename):
    """Return the frequencies in Hz and the powers in dBm of trace 1."""
    with open(filename, newline="", encoding="utf-8-sig") as f:
        rows = [row for row in csv.reader(f) if row]
    names = [row[0] for row in rows]
    try:
        trace = names.index("Trace 1", names.index("[Traces]"))
        points = int(rows[trace + 1][1])
        # After the number of points come the first and the last frequency, then power and frequency of every point
        table = np.array([row[:2] for row in rows[trace + 4:trace + 4 + points]], float)
    except (ValueError, IndexError):
        raise SystemExit(f"{filename} is not a spectrum exported as .csv from SignalVu-PC") from None
    if len(table) < points:
        raise SystemExit(f"{filename} should have {points} points and has {len(table)}")
    return table[:, 1], table[:, 0]


def noise_temperature(hot_power, cold_power, hot_temperature, cold_temperature):
    """Noise temperature in K, from the output powers in dB and the temperatures of the sources in K."""
    y = 10 ** ((hot_power - cold_power) / 10)
    y[y <= 1] = np.nan      # no result where the hot source does not give more power
    return (hot_temperature - y * cold_temperature) / (y - 1)


def noise_figure(temperature):
    """Noise figure in dB, from the noise temperature in K."""
    return 10 * np.log10(1 + temperature / T0)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hot", type=pathlib.Path, help="the .csv file with the hot source, or with the noise source on")
    parser.add_argument("cold", type=pathlib.Path, help="the .csv file with the cold source, or with the noise source off")
    hot = parser.add_mutually_exclusive_group(required=True)
    hot.add_argument("--hot-temperature", type=float, help="temperature of the hot source in K")
    hot.add_argument("--enr-db", type=float,
                     help="constant excess noise ratio in dB, referenced to 290 K with the source off at 290 K")
    parser.add_argument("--cold-temperature", type=float, required=True,
                        help="temperature of the cold source in K, e.g. 77 for a load in liquid nitrogen")
    parser.add_argument("--save", type=pathlib.Path,
                        help="name of the results without .csv or .pdf (default: the name of the hot file and _noise)")
    args = parser.parse_args()
    if not math.isfinite(args.cold_temperature) or args.cold_temperature <= 0:
        parser.error("give a finite, positive cold temperature in kelvin")
    if args.enr_db is not None:
        if args.cold_temperature != T0:
            parser.error("--enr-db assumes --cold-temperature 290. Otherwise give both temperatures")
        try:
            args.hot_temperature = T0 * (1 + 10 ** (args.enr_db / 10))
        except OverflowError:
            parser.error("the excess noise ratio is too large")
    if not math.isfinite(args.hot_temperature) or args.hot_temperature <= args.cold_temperature:
        parser.error("the hot source must be warmer than the cold one")

    freq, hot_power = read_spectrum(args.hot)
    cold_freq, cold_power = read_spectrum(args.cold)
    if not np.array_equal(freq, cold_freq):
        parser.error("the two files have different frequencies. Measure both with the same settings")
    temperature = noise_temperature(hot_power, cold_power, args.hot_temperature, args.cold_temperature)
    missing = np.isnan(temperature).sum()
    if missing == freq.size:
        parser.error("the hot source gives no more power than the cold one. Are the two files exchanged?")
    if missing:
        print(f"No result at {missing} of {freq.size} frequencies, where the hot source gives no more power")
    figure = noise_figure(temperature)
    print(f"Median noise temperature {np.nanmedian(temperature):.1f} K, median noise figure {np.nanmedian(figure):.2f} dB")

    save = args.save or args.hot.with_name(args.hot.stem + "_noise")
    for extension in (".csv", ".pdf"):
        path = pathlib.Path(f"{save}{extension}")
        if path.exists() and (path.samefile(args.hot) or path.samefile(args.cold)):
            parser.error("the output would overwrite an input spectrum. Choose another --save name")
    np.savetxt(f"{save}.csv", np.column_stack([freq, temperature, figure]), delimiter=",", comments="",
               header="frequency (Hz),noise temperature (K),noise figure (dB)", fmt=["%.0f", "%.3f", "%.4f"])

    # The noise-source notebook also displayed the measured hot/cold ratio.
    use_enr = args.enr_db is not None
    fig, axes = plt.subplots(4 if use_enr else 3, sharex=True, figsize=(7, 10 if use_enr else 8))
    axes[0].plot(freq / 1e6, hot_power, label=f"hot, {args.hot_temperature:g} K")
    axes[0].plot(freq / 1e6, cold_power, label=f"cold, {args.cold_temperature:g} K")
    axes[0].set_ylabel("Power (dBm)")
    axes[0].legend()
    if use_enr:
        axes[1].plot(freq / 1e6, hot_power - cold_power)
        axes[1].set_ylabel("Y factor (dB)")
    axes[-2].plot(freq / 1e6, temperature)
    axes[-2].set_ylabel("Noise temperature (K)")
    axes[-1].plot(freq / 1e6, figure)
    axes[-1].set_ylabel("Noise figure (dB)")
    axes[-1].set_xlabel("Frequency (MHz)")
    for axis in axes:
        axis.grid(True)
    fig.savefig(f"{save}.pdf", bbox_inches="tight")
    print(f"Saved {save}.csv and {save}.pdf")


if __name__ == "__main__":
    main()
