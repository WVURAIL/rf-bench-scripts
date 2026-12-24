# Keysight network analyzer

These scripts are for a Keysight FieldFox network analyzer.

| Script | What it does |
| --- | --- |
| `measure_two_port_s_parameters.py` | Measures S11, S12, S21 and S22 of an amplifier or other two-port device |
| `copy_files.py` | Copies files that are stored on the analyzer |

To measure S11 of an antenna, use [measure_s11.py](https://github.com/WVURAIL/chime-antenna-tests/blob/main/scripts/measure_s11.py) in chime-antenna-tests. [Its guide](https://github.com/WVURAIL/chime-antenna-tests#measure-an-antenna) also explains the calibration.

## Install the VISA library

The scripts need a VISA library to reach the analyzer. Use one of these:

- [Keysight IO Libraries Suite](https://www.keysight.com/us/en/lib/software-detail/computer-software/io-libraries-suite-downloads-2175637.html)
- NI-VISA for [Windows and macOS](https://pyvisa.readthedocs.io/en/latest/faq/getting_nivisa.html#faq-getting-nivisa) or [Linux](https://www.ni.com/en-us/support/downloads/drivers/download.ni-linux-device-drivers.html#409880)

Then install the Python packages, as in the [main README](../../README.md#install).

## Measure

Connect the analyzer, start the script from this folder, and follow its questions:

```sh
python measure_two_port_s_parameters.py --folder C:\Users\me\measurements
```

| Option | What it sets | Without it |
| --- | --- | --- |
| `--folder` | Where the results go | `C:\Users\RadioLab\Desktop\Testing\` |
| `--start`, `--stop` | The frequency range in Hz | 10 MHz to 2 GHz |
| `--plot` | Also saves a plot of each S-parameter in dB | No plots |
| `--address` | The address of the analyzer, such as `TCPIP0::192.168.1.1::inst0::INSTR` | The first instrument that the library lists |
| `--visa-library` | The VISA library file, such as `C:\Windows\System32\visa64.dll` | PyVISA finds one |

The script saves an `.s2p` file for each device in the folder `Touchstone_Files`, and the plots in `S_Plots`.
On Linux and macOS, always give `--folder`: the folder used without it is a Windows path.

## Copy files from the analyzer

For measurements that were saved on the analyzer itself. Without a name, the script lists the files:

```sh
python copy_files.py --address TCPIP0::192.168.1.1::inst0::INSTR
python copy_files.py --address TCPIP0::192.168.1.1::inst0::INSTR --folder measurements LNA7.s2p LNA8.s2p
```

Use the address of your analyzer. Without `--address`, it is the first instrument that the library lists.
This script follows Keysight's programming guide and has only been tested with a pretend analyzer, so check the first files you copy.

Pranav Sanghavi and Joseph Shepard wrote `measure_two_port_s_parameters.py` in 2021. `copy_files.py` follows a script that Jacob Hanni wrote in 2019.
