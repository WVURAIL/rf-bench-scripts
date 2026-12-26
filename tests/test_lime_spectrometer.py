"""Exercise the LimeSDR recorder without a radio or the SoapySDR bindings."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import h5py
import numpy as np

from instruments.lime_spectrometer import BINS, record


class LimeRecorderTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "capture.h5"
        self.radio = Mock()
        self.api = SimpleNamespace(Device=Mock(return_value=self.radio), SOAPY_SDR_RX=1,
                                   SOAPY_SDR_CF32="CF32", SOAPY_SDR_HAS_TIME=4)
        self.radio.activateStream.return_value = 0
        self.radio.getSampleRate.return_value = 30e6
        self.radio.getFrequency.return_value = 1420e6
        self.radio.getGain.return_value = 52.5
        self.radio.getAntenna.return_value = "LNAL"

    def supply(self, samples, chunk=BINS):
        offset = 0

        def read(stream, buffers, count):
            nonlocal offset
            length = min(chunk, count, len(samples) - offset)
            buffers[0][:length] = samples[offset:offset + length]
            result = SimpleNamespace(ret=length, timeNs=round(offset * 1e9 / 30e6), flags=4)
            offset += length
            return result

        self.radio.readStream.side_effect = read

    def test_power_and_timestamps_across_short_reads(self):
        # Discard the strong DC frame. Accumulate the next two frames per row.
        tones = np.exp(2j * np.pi * np.arange(BINS) / BINS)
        self.supply(np.concatenate((np.full(BINS, 50), tones, 2 * tones, tones.conj(), tones.conj())), 1020)
        record(self.api, self.path, rows=2, integrations=2)
        with h5py.File(self.path) as file:
            self.assertEqual(file["timestream"].dtype, np.complex64)
            self.assertEqual(file["timestampNs"].dtype, np.uint64)
            expected = np.zeros((2, 4080))
            expected[0, 1] = 5 * 4080**2
            expected[1, -1] = 2 * 4080**2
            np.testing.assert_allclose(file["timestream"][:], expected, rtol=1e-5, atol=1e-5)
            np.testing.assert_array_equal(file["timestampNs"][:], [[272000], [544000]])
            self.assertEqual(file.attrs["complete_rows"], 2)
            self.assertEqual(file.attrs["gain_db"], 52.5)
        self.radio.deactivateStream.assert_called_once()
        self.radio.closeStream.assert_called_once()

    def test_original_defaults_and_fft_order(self):
        self.supply(np.ones(31 * BINS))
        record(self.api, self.path)
        self.api.Device.assert_called_once_with({"driver": "lime"})
        self.radio.setFrequency.assert_called_once_with(1, 0, 1420e6)
        self.radio.setSampleRate.assert_called_once_with(1, 0, 30e6)
        self.radio.setGain.assert_called_once_with(1, 0, 53)
        self.radio.setAntenna.assert_not_called()
        self.radio.setupStream.assert_called_once_with(1, "CF32", [0])
        with h5py.File(self.path) as file:
            self.assertEqual(file["timestream"].shape, (1, 4080))
            self.assertEqual(file["timestream"][0, 0], 30 * 4080**2)
            self.assertEqual(file["timestampNs"][0, 0], 4080000)
            self.assertEqual(file.attrs["antenna"], "LNAL")

    def test_receive_input(self):
        self.supply(np.ones(2 * BINS))
        self.radio.getAntenna.return_value = "LNAW"
        record(self.api, self.path, integrations=1, antenna="LNAW")
        self.radio.setAntenna.assert_called_once_with(1, 0, "LNAW")
        with h5py.File(self.path) as file:
            self.assertEqual(file.attrs["antenna"], "LNAW")

    def test_stalled_read_keeps_only_complete_rows(self):
        self.supply(np.ones(2 * BINS + 5))
        with self.assertRaisesRegex(RuntimeError, "readStream returned 0"):
            record(self.api, self.path, rows=2, integrations=1)
        with h5py.File(self.path) as file:
            self.assertEqual(file["timestream"].shape, (1, BINS))
            self.assertEqual(file["timestampNs"].shape, (1, 1))
            self.assertEqual(file.attrs["complete_rows"], 1)
            self.assertEqual(file.attrs["requested_rows"], 2)
        self.radio.deactivateStream.assert_called_once()
        self.radio.closeStream.assert_called_once()

    def test_no_overwrite_or_device_access_for_invalid_requests(self):
        for options in (dict(rows=0), dict(integrations=-1), dict(sample_rate=0),
                        dict(frequency=float("nan")), dict(gain=float("inf"))):
            with self.assertRaises(ValueError):
                record(self.api, self.path, **options)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b"previous")
        with self.assertRaises(FileExistsError):
            record(self.api, self.path)
        self.assertEqual(self.path.read_bytes(), b"previous")
        self.api.Device.assert_not_called()

    def test_no_timestamp(self):
        self.radio.readStream.return_value = SimpleNamespace(ret=BINS, flags=0, timeNs=0)
        with self.assertRaisesRegex(RuntimeError, "timestamp"):
            record(self.api, self.path)
        self.radio.deactivateStream.assert_called_once()
        self.radio.closeStream.assert_called_once()

    def test_gap_during_short_read(self):
        self.radio.readStream.side_effect = [
            SimpleNamespace(ret=1020, flags=4, timeNs=0),
            SimpleNamespace(ret=1020, flags=4, timeNs=68000),
        ]
        with self.assertRaisesRegex(RuntimeError, "Discontinuous"):
            record(self.api, self.path)
        with h5py.File(self.path) as file:
            self.assertEqual(file.attrs["complete_rows"], 0)
        self.radio.closeStream.assert_called_once()

    def test_activation_failure_still_closes_the_stream(self):
        self.radio.activateStream.return_value = -1
        with self.assertRaisesRegex(RuntimeError, "activateStream"):
            record(self.api, self.path)
        self.radio.deactivateStream.assert_not_called()
        self.radio.closeStream.assert_called_once()
