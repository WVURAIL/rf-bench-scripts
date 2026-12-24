# Keysight network analyzer

These scripts measure S-parameters with a Keysight FieldFox network analyzer. They were written for Windows.

| Script | What it measures |
| --- | --- |
| `measure_s11.py` | S11 of both ports of an antenna |
| `measure_two_port_s_parameters.py` | S11, S12, S21 and S22 of a two-port device |
| `copy_files.py` | Nothing. It copies files that are stored on the analyzer |

`vna_control.py` has the functions that the first two use.

## Install the VISA library

The scripts need a VISA library to reach the analyzer. Use one of these:

- [Keysight IO Libraries Suite](https://www.keysight.com/us/en/lib/software-detail/computer-software/io-libraries-suite-downloads-2175637.html)
- NI-VISA for [Windows and macOS](https://pyvisa.readthedocs.io/en/latest/faq/getting_nivisa.html#faq-getting-nivisa) or [Linux](https://www.ni.com/en-us/support/downloads/drivers/download.ni-linux-device-drivers.html#409880)

Then install the Python packages, as in the [main README](../../README.md#install).

## Measure

Connect the analyzer, start a script from this folder, and follow its questions:

```sh
python measure_two_port_s_parameters.py --folder C:\Users\me\measurements
```

| Option | What it sets | Without it |
| --- | --- | --- |
| `--folder` | Where the results go | `C:\Users\RadioLab\Desktop\Testing\` |
| `--start`, `--stop` | The frequency range in Hz | 10 MHz to 2 GHz |
| `--visa-library` | The VISA library file | `measure_s11.py` uses `C:\Windows\System32\visa64.dll`. The two-port script lets PyVISA find one |

The `.s1p` and `.s2p` files are saved in `Touchstone_Files`, and the Smith charts of `measure_s11.py` in `Smith_Charts`.

The scripts use the first instrument that the library lists, so disconnect any others.

## Copy files from the analyzer

For measurements that were saved on the analyzer itself. Without a name, the script lists the files:

```sh
python copy_files.py --address TCPIP0::192.168.1.1::inst0::INSTR
python copy_files.py --address TCPIP0::192.168.1.1::inst0::INSTR --folder measurements LNA7.s2p LNA8.s2p
```

Use the address of your analyzer. Without `--address`, it is the first instrument that the library lists.
This script follows Keysight's programming guide and has only been tested with a pretend analyzer, so check the first files you copy.

Pranav Sanghavi and Joseph Shepard wrote the two measuring scripts in 2021. `copy_files.py` follows a script that Jacob Hanni wrote in 2019.
