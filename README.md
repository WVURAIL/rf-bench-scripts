# rf-bench-scripts

Python scripts for RF bench work: they control the instruments, and plot what was measured.

Only scripts for RF bench instruments and their measurements go here.

## Install

Python 3.12 or newer. From this folder:

```sh
python -m pip install -r requirements.txt
```

`python <script> --help` lists the options of the Keysight scripts, `hp8970a.py` and the first five plotting scripts.

## Control an instrument

| Script | Instrument | What it saves |
| --- | --- | --- |
| [measure_s11.py](instruments/keysight_vna/measure_s11.py) | Keysight FieldFox network analyzer | S11 of both ports of an antenna: `.s1p` files and Smith charts |
| [measure_two_port_s_paramters.py](instruments/keysight_vna/measure_two_port_s_paramters.py) | Keysight FieldFox network analyzer | All four S-parameters of an amplifier or other two-port device: an `.s2p` file |
| [hp8970a.py](instruments/hp8970a.py) | HP 8970A noise figure meter, through a Prologix Ethernet-GPIB converter | Gain and noise figure against frequency: a `.npy` file |
| [RSA306B_example_python_access_windows.py](instruments/RSA306B_example_python_access_windows.py) | Tektronix RSA306B spectrum analyzer, on Windows with its `RSA_API.dll` | Nothing. It shows live data, as an example of how to read this analyzer |

The Keysight scripts have [their own guide](instruments/keysight_vna/README.md).

## Plot measurements

The first four scripts read every matching file in the folder given with `-dir`, in alphabetical order, and save the plots there.

| Script | Plots | Files it reads |
| --- | --- | --- |
| [logmag.py](plotting/logmag.py) | Gain and reflection in dB. With exactly two `*-40dBm*.s2p` files, also the difference of their gains | `*.s2p`, and simulated `*sim.s2p` and `*gain*.txt` |
| [smith.py](plotting/smith.py) | Smith charts | `*L.s2p`, and simulated `*Real_Imag.s2p` |
| [stability.py](plotting/stability.py) | Whether an amplifier is stable or could oscillate: the K and Mu factors | `*L.s2p`, and simulated `*Real_Imag.s2p` |
| [noise_figure.py](plotting/noise_figure.py) | Noise figure and gain | `*hp8970b_nf.npy` from `hp8970a.py`, and simulated `*nf2.txt` |
| [plot_s2p.py](plotting/plot_s2p.py) | All four S-parameters of one file, in dB | The `.s2p` file given with `-f` |
| [antpy.py](plotting/antpy.py) | Antenna patterns and S11 from an antenna range | The `.mat` file named after the script, without `.mat` |

For example, to compare two amplifiers:

```sh
python plotting/logmag.py -dir ~/measurements -label "Amplifier 1" "Amplifier 2"
```

[make_all_plots.py](plotting/make_all_plots.py) has plotting functions to use from your own script. [An old script](legacy/make_all_plots_example.py) shows how.

## Old scripts

[legacy](legacy/) keeps earlier scripts as they were, for reference. Many have the folders of one computer written into them.

## Tests

The tests use made-up data and pretend instruments, so they need no equipment:

```sh
python -m unittest discover -s tests
python tests/test_one_port_workflow.py
python tests/test_scpi_unchanged.py
```

## License

The [MIT license](instruments/keysight_vna/LICENSE) covers the Keysight scripts and their 2021 originals.
