# Old scripts

These are kept for reference and are not maintained. Many have the folders of one computer written into them, so change those before you run one.
The current scripts are listed in the [main README](../README.md).

| Script | What it did | Use now |
| --- | --- | --- |
| `VNA_LAN_Data_Transfer.py`, `VNA_LAN_Upgrade_Data_Transfer.py` | Copied measurements saved on a FieldFox network analyzer over the network and plotted them | [Keysight scripts](../instruments/keysight_vna/) |
| `VNA_USB_U2.py`, `VNA_USB_Upgrade_Data_Transfer.py` | Copied amplifier measurements from a USB drive and plotted them | `logmag.py` |
| `VNA_USB_Data_Transfer.py` | Plotted a measurement on a USB drive | `logmag.py` |
| `multi_LNAgraph_comp_all.py`, `singular_s2p_read.py` | Compared the measurements of two amplifiers | `logmag.py` |
| `RSA_CSV_Processor.py` | Worked out a noise figure from two spectrum analyzer recordings, with the noise source on and off | |
| `stab_factor_rev3.py` | Plotted the stability of two amplifiers. It uses only the sizes of the S-parameters, so its K factor is approximate | `stability.py` |
| `make_all_plots_early.py` | An earlier version of `make_all_plots.py` | `make_all_plots.py` |
| `make_all_plots_example.py` | Made every plot for two amplifier boards with `make_all_plots.py` | |
| `vna_control.py` | The first version of the Keysight scripts | [Keysight scripts](../instruments/keysight_vna/) |
| `keysight_vna_2021/` | The Keysight scripts as they were in 2021 | [Keysight scripts](../instruments/keysight_vna/) |

`stab_factor_rev3.py`, `make_all_plots_early.py` and `make_all_plots_example.py` need the `plotting` folder. On Linux or macOS, start them with `PYTHONPATH=../plotting`.
