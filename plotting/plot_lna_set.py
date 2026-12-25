"""Make eight JPEG plots from the four Touchstone files of an LNA run.

Give the common path before _13L.s2p, _23L.s2p, _13H.s2p and _23H.s2p.
The input folder can be on a USB drive or contain files copied from a FieldFox.
"""
import argparse
import io
from pathlib import Path

import numpy as np
import skrf as rf
from matplotlib.figure import Figure


SUFFIXES = ("13L", "23L", "13H", "23H")
TRACES = {"S11": (0, 0), "S21": (1, 0), "S12": (0, 1), "S22": (1, 1)}


def touchstone_bytes(raw):
    """Some old LAN copies include the IEEE 488.2 definite-length block wrapper."""
    if not (raw.startswith(b"#") and raw[1:2].isdigit()):
        return raw
    digits = int(raw[1:2])
    start = 2 + digits
    size = raw[2:start]
    if not digits or len(size) != digits or not size.isdigit():
        raise ValueError("invalid FieldFox block header")
    end = start + int(size)
    if len(raw) < end or raw[end:] not in (b"", b"\n", b"\r", b"\r\n"):
        raise ValueError("FieldFox block length does not match the file")
    return raw[start:end]


def read_network(path):
    """Read Touchstone text without modifying the original measurement."""
    try:
        text = touchstone_bytes(path.read_bytes()).decode("utf-8-sig")
        stream = io.StringIO(text)
        stream.name = path.name
        network = rf.Network()
        network.read_touchstone(stream)
        if network.nports != 2 or not network.f.size:
            raise ValueError("expected two ports and at least one frequency")
        if not np.isfinite(network.f).all() or not np.isfinite(network.s).all():
            raise ValueError("nonfinite frequency or S-parameter")
        return network
    except (ValueError, IndexError, TypeError, AttributeError, NotImplementedError) as error:
        raise ValueError(f"Cannot read {path}: {error}") from error


def plot(network, title, traces):
    fig = Figure(figsize=(9, 5), layout="constrained")
    ax = fig.subplots()
    for label in traces:
        row, col = TRACES[label]
        ax.plot(network.f / 1e6, network.s_db[:, row, col], label=label)
    ax.set(xlabel="Frequency (MHz)", ylabel="Magnitude (dB)", title=title)
    ax.grid(alpha=0.25)
    ax.legend()
    return fig


def plot_set(prefix, output, dpi=180):
    """Check all inputs and output names before writing the first image."""
    if not prefix.name or prefix.name == "..":
        raise ValueError("supply the run name after the directory")
    inputs = {}
    for path in prefix.parent.iterdir():
        if path.is_file() and path.suffix.lower() == ".s2p":
            inputs.setdefault(path.stem.casefold(), []).append(path)
    jobs = []
    for suffix in SUFFIXES:
        stem = f"{prefix.name}_{suffix}"
        matches = inputs.get(stem.casefold(), [])
        if len(matches) != 1:
            raise ValueError(f"Expected one {stem}.s2p in {prefix.parent}, found {len(matches)}")
        network = read_network(matches[0])
        selected = ("S21",) if suffix.endswith("L") else ("S11", "S12", "S22")
        for tag, traces in [("", selected), ("A", tuple(TRACES))]:
            target = output / f"{stem}{tag}.jpg"
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"{target} exists already. Choose a different output folder")
            jobs.append((network, stem, traces, target))
    output.mkdir(parents=True, exist_ok=True)
    for network, stem, traces, target in jobs:
        fig = plot(network, stem, traces)
        with target.open("xb") as file:
            fig.savefig(file, format="jpeg", dpi=dpi)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path, help="run path, e.g. measurements/LNA7")
    parser.add_argument("output", type=Path, help="folder for eight new plots")
    parser.add_argument("--dpi", type=int, default=180, help="image resolution (default 180)")
    args = parser.parse_args()
    if args.dpi < 1:
        parser.error("dpi must be positive")
    try:
        plot_set(args.prefix, args.output, args.dpi)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Saved eight plots in {args.output}")


if __name__ == "__main__":
    main()
