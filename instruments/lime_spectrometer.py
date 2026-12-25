"""Record integrated power spectra from LimeSDR channel 0 to a new HDF5 file."""

import argparse
from contextlib import contextmanager
import math
from pathlib import Path

import h5py
import numpy as np
from scipy.fftpack import fft


# Keep the FFT length, unshifted bin order and dataset types of lime_spectrometer.py
# from the lab's 2018 observations folder.
BINS = 4080


@contextmanager
def receive(radio, api):
    stream = radio.setupStream(api.SOAPY_SDR_RX, api.SOAPY_SDR_CF32, [0])
    try:
        status = radio.activateStream(stream)
        if status != 0:
            raise RuntimeError(f"activateStream returned {status}")
        try:
            yield stream
        finally:
            radio.deactivateStream(stream)
    finally:
        radio.closeStream(stream)


def frames(radio, stream, time_flag, rate):
    """Yield the first timestamp and a reusable buffer for each contiguous FFT frame."""
    samples = np.empty(BINS, dtype=np.complex64)
    expected = None
    while True:
        filled = 0
        while filled < BINS:
            remaining = BINS - filled
            result = radio.readStream(stream, [samples[filled:]], remaining)
            if not 0 < result.ret <= remaining:
                raise RuntimeError(f"readStream returned {result.ret} for {remaining} requested samples")
            if not result.flags & time_flag or result.timeNs < 0:
                raise RuntimeError("Missing or invalid device timestamp")
            # Allow for rounding the two sample times to whole nanoseconds.
            if expected is not None and abs(result.timeNs - expected) > 2:
                raise RuntimeError(f"Discontinuous samples at device timestamp {result.timeNs} ns")
            if filled == 0:
                timestamp = result.timeNs
            expected = result.timeNs + round(result.ret * 1e9 / rate)
            filled += result.ret
        yield timestamp, samples


def record(api, output, *, rows=1, integrations=30, sample_rate=30e6, frequency=1420e6, gain=53, antenna=None):
    """Keep completed rows on interruption. Never replace an existing file.

    antenna is the name of the receive input. Without it, the driver chooses one.
    """
    if rows <= 0 or integrations <= 0:
        raise ValueError("Rows and integrations must be positive")
    if not all(math.isfinite(x) for x in (sample_rate, frequency, gain)) or min(sample_rate, frequency) <= 0:
        raise ValueError("Use positive sample rate and frequency and a finite gain")
    if output.exists():
        raise FileExistsError(f"{output} already exists")

    radio = api.Device(dict(driver="lime"))
    rx = api.SOAPY_SDR_RX
    if antenna is not None:
        radio.setAntenna(rx, 0, antenna)
    radio.setSampleRate(rx, 0, sample_rate)
    radio.setFrequency(rx, 0, frequency)
    radio.setGain(rx, 0, gain)
    rate = radio.getSampleRate(rx, 0)
    if not math.isfinite(rate) or rate <= 0:
        raise RuntimeError("Invalid sample rate reported by the receiver")
    power = np.empty(BINS, dtype=np.complex64)
    with h5py.File(output, "x") as file:
        file.attrs.update(sample_rate_hz=rate,
                          center_frequency_hz=radio.getFrequency(rx, 0),
                          gain_db=radio.getGain(rx, 0), antenna=radio.getAntenna(rx, 0),
                          integrations=integrations,
                          requested_rows=rows, complete_rows=0)
        spectra = file.create_dataset("timestream", (0, BINS), maxshape=(None, BINS), dtype=np.complex64)
        times = file.create_dataset("timestampNs", (0, 1), maxshape=(None, 1), dtype=np.uint64)
        with receive(radio, api) as stream:
            # Discard the first frame, as in the original recorder.
            source = frames(radio, stream, api.SOAPY_SDR_HAS_TIME, rate)
            next(source)
            for row in range(rows):
                power.fill(0)
                for _ in range(integrations):
                    timestamp, samples = next(source)
                    spectrum = fft(samples)
                    power += spectrum * spectrum.conjugate()
                spectra.resize(row + 1, axis=0)
                times.resize(row + 1, axis=0)
                spectra[row] = power
                times[row, 0] = timestamp
                file.attrs.modify("complete_rows", row + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("output", type=Path, help="new HDF5 file")
    parser.add_argument("--rows", type=int, default=1, help="number of spectra to save")
    parser.add_argument("--integrations", type=int, default=30, help="FFTs to sum per spectrum")
    parser.add_argument("--sample-rate", type=float, default=30e6, help="samples per second")
    parser.add_argument("--frequency", type=float, default=1420e6, help="center frequency in Hz")
    parser.add_argument("--gain", type=float, default=53, help="receiver gain in dB")
    parser.add_argument("--antenna", default=argparse.SUPPRESS,
                        help="receive input, for example LNAW. Without it, the driver chooses")
    options = parser.parse_args()
    try:
        import SoapySDR
    except ImportError:
        parser.error("Install the SoapySDR Python bindings and the LimeSDR driver for this Python environment")
    try:
        record(SoapySDR, **vars(options))
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
