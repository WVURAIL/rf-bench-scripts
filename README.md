# rf-bench-scripts

Python scripts for RF bench work: they control the instruments, and plot what was measured.

Only scripts for RF bench instruments and their measurements go here.

## Install

Python 3.12 or newer. From this folder:

```sh
python -m pip install -r requirements.txt
```

`python <script> --help` lists the options of every script except `rsa306b_example.py`.

## Control an instrument

| Script | Instrument | What it saves |
| --- | --- | --- |
| [measure_two_port_s_parameters.py](instruments/keysight_vna/measure_two_port_s_parameters.py) | Keysight FieldFox network analyzer | All four S-parameters of an amplifier or other two-port device: an `.s2p` file |
| [copy_files.py](instruments/keysight_vna/copy_files.py) | Keysight FieldFox network analyzer | Copies of files that are stored on the analyzer |
| [hp8970a.py](instruments/hp8970a.py) | HP 8970A noise figure meter, through a Prologix Ethernet-GPIB converter | Gain and noise figure against frequency: a `.npy` file |
| [lime_spectrometer.py](instruments/lime_spectrometer.py) | LimeSDR through SoapySDR | Integrated power spectra and receiver timestamps in HDF5 |
| [rsa306b_example.py](instruments/rsa306b_example.py) | Tektronix RSA306B spectrum analyzer, on Windows with its `RSA_API.dll` | Nothing. It shows live data, as an example of how to read this analyzer |

The Keysight scripts have [their own guide](instruments/keysight_vna/README.md).

To measure S11 of an antenna with the FieldFox, use `measure_s11.py` in [chime-antenna-tests](https://github.com/WVURAIL/chime-antenna-tests). Its options set the frequencies and the folder, so it also works for other antennas.

### Record a LimeSDR spectrum

Install the SoapySDR Python bindings and the LimeSDR driver for the Python environment you use at the bench.
Connect a LimeSDR and choose a new output file. For example, to save ten spectra from channel 0, run

```sh
python instruments/lime_spectrometer.py observation.h5 --rows 10
```

The default is one row at 1,420 MHz, 30 million samples per second and 53 dB gain.
On a LimeSDR with several inputs, name the one that the antenna is on, for example `--antenna LNAW`.
Without this option the driver chooses, and the script cannot tell that nothing is connected there.
The script discards the first frame and sums 30 unshifted 4,080-point FFT power spectra per row.
This preserves the measurement format of `lime_spectrometer.py` from the lab's 2018 observations folder.
For a 2,048-bin polyphase filter bank in GNU Radio, see the [DSPIRA LimeSDR spectrometer](https://github.com/WVURAIL/gr-radio_astro/blob/new-site/examples/dspira/spectrometry/limesdr-polyphase-spectrometer.grc).

- `timestream` holds one complex64 vector per row. The real part is summed power in FFT order, with the center frequency at index 0.
- `timestampNs` holds one uint64 per row in a single column. It marks the first sample of the last FFT that went into the row, in device nanoseconds.
- File attributes record the sample rate, center frequency, gain, input and number of integrations. After an interrupted run, use only the first `complete_rows` rows.

The script refuses to overwrite a file. It combines short reads and stops on a stream error, a missing timestamp or a gap between two reads.
If it stops because of a gap, leave out the last complete row too, because the gap can lie inside it. A gap inside the last read of a run goes unnoticed.
The tests simulate a receiver. Check the input, frequency, gain and timestamps on the bench before using the results for observations.

## Plot measurements

The first four scripts read every matching file in the folder given with `-dir`, in alphabetical order, and save the plots there.

| Script | Plots | Files it reads |
| --- | --- | --- |
| [logmag.py](plotting/logmag.py) | Gain and reflection in dB. With exactly two `*-40dBm*.s2p` files, also the difference of their gains, and where it is largest | `*.s2p`, and simulated `*sim.s2p` and `*gain*.txt` |
| [smith.py](plotting/smith.py) | Smith charts | `*L.s2p`, and simulated `*Real_Imag.s2p` |
| [stability.py](plotting/stability.py) | Whether an amplifier is stable or could oscillate: the K and Mu factors | `*L.s2p`, and simulated `*Real_Imag.s2p` |
| [noise_figure.py](plotting/noise_figure.py) | Noise figure and gain | `*hp8970b_nf.npy` from `hp8970a.py`, and simulated `*nf2.txt` |
| [y_factor.py](plotting/y_factor.py) | Noise temperature and noise figure, from the noise with a hot and with a cold source | Two `.csv` files from the Tektronix RSA306B, exported in SignalVu-PC |
| [plot_s2p.py](plotting/plot_s2p.py) | All four S-parameters of one file, in dB | The `.s2p` file given with `-f` |
| [plot_lna_set.py](plotting/plot_lna_set.py) | Eight JPEG plots of one LNA run, with the same S-parameters in each plot as in the 2019 scripts | Four `.s2p` files with the same run name |
| [antenna_range.py](plotting/antenna_range.py) | Antenna patterns and S11 from an antenna range | One `.mat` file. Give its name without `.mat` |

For example, to compare two amplifiers:

```sh
python plotting/logmag.py -dir ~/measurements -label "Amplifier 1" "Amplifier 2"
```

Give one label for every matching file in the folder, in alphabetical order of
the file names, or leave out `-label`.

An LNA run is four files: 13 and 23, each measured at low power (L) and at high
power (H). Use the folder on the USB drive, or first copy the measurements from
the analyzer with `copy_files.py`. For example, if the
files in `measurements` are `LNA7_13L.s2p`, `LNA7_23L.s2p`, `LNA7_13H.s2p` and
`LNA7_23H.s2p`, run

```sh
python plotting/plot_lna_set.py measurements/LNA7 plots/LNA7
```

The L plots show S21 and the H plots show S11, S12 and S22. Each companion
plot ending in A shows all four traces. Old LAN transfers with a FieldFox
block header work too. The script reads all four files before saving any
images and stops if any of the eight output names already exists.

To get the noise temperature of an amplifier from two loads, one at room temperature and one in liquid nitrogen:

```sh
python plotting/y_factor.py hot.csv cold.csv --hot-temperature 296 --cold-temperature 77
```

For a switched noise source, use the on trace first and the off trace second.
The CHIME antenna study used a constant excess noise ratio (ENR) of 5.26 dB
and an off temperature of 290 K. To reproduce that calculation on a copy
of a matched pair of SignalVu-PC exports, run

```sh
python plotting/y_factor.py on.csv off.csv --enr-db 5.26 --cold-temperature 290 --save receiver
```

This writes `receiver.csv` and `receiver.pdf` in the current directory.
Choose an unused output name. The extra panel shows the Y factor in dB,
the difference between the two power traces. The hot temperature is
290 K multiplied by `1 + 10^(ENR/10)`. As in the lab notebook, the
noise figure in dB is `ENR - 10 log10(Y - 1)` for a *linear* power
ratio Y above one. Check the source's own calibration before using
this approximation over a wide band. For other load temperatures
give both temperatures explicitly.

Kevin Bandura contributed to the plotting scripts. `y_factor.py`, `copy_files.py` and `plot_lna_set.py` follow scripts that Jacob Hanni wrote in 2019.
The older scripts are [in the history](https://github.com/WVURAIL/rf-bench-scripts/tree/f3f709dc623582bcd3f91bb5ad2701c3f978085a), in the folders `legacy`, `rflab_scripts` and `keysight_na`.

## Tests

The tests use made-up data and pretend instruments, so they need no equipment:

```sh
python -m unittest discover -s tests
```

## License

The [MIT license](instruments/keysight_vna/LICENSE) covers the Keysight scripts.
