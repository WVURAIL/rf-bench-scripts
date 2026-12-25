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
| [rsa306b_example.py](instruments/rsa306b_example.py) | Tektronix RSA306B spectrum analyzer, on Windows with its `RSA_API.dll` | Nothing. It shows live data, as an example of how to read this analyzer |

The Keysight scripts have [their own guide](instruments/keysight_vna/README.md).

To measure S11 of an antenna with the FieldFox, use `measure_s11.py` in [chime-antenna-tests](https://github.com/WVURAIL/chime-antenna-tests). Its options set the frequencies and the folder, so it also works for other antennas.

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

Kevin Bandura contributed to the plotting scripts. `y_factor.py`, `copy_files.py` and `plot_lna_set.py` follow scripts that Jacob Hanni wrote in 2019.
The older scripts are [in the history](https://github.com/WVURAIL/rf-bench-scripts/tree/f3f709dc623582bcd3f91bb5ad2701c3f978085a), in the folders `legacy`, `rflab_scripts` and `keysight_na`.

## Tests

The tests use made-up data and pretend instruments, so they need no equipment:

```sh
python -m unittest discover -s tests
```

## License

The [MIT license](instruments/keysight_vna/LICENSE) covers the Keysight scripts.
