"""Copy files that are stored on a Keysight FieldFox to this computer.

Use it for measurements that were saved on the analyzer itself, such as calibrated .s2p files.
Without a file name, it lists the files in the current folder of the analyzer.
"""
import argparse
import pathlib
import re

import pyvisa


def check_errors(analyzer):
    """Stop if the analyzer reports an error, such as a file that does not exist."""
    error = analyzer.query("SYSTem:ERRor?").strip()
    if int(error.split(",")[0]) != 0:
        raise SystemExit(f"The analyzer reports: {error}")


def copy_file(analyzer, name, folder):
    """Save one file of the analyzer in the folder, byte for byte, and return the path of the copy."""
    copy = folder / re.split(r"[\\/]", name)[-1]
    if copy.exists():
        raise SystemExit(f"{copy} exists already. Choose another --folder")
    try:
        # https://helpfiles.keysight.com/csg/FFProgrammingHelpWebHelp/MMEMory_DATA.htm
        data = analyzer.query_binary_values(f'MMEMory:DATA? "{name}"', datatype="B", container=bytes)
    except pyvisa.errors.VisaIOError:
        check_errors(analyzer)      # there is no answer when the file does not exist
        raise
    check_errors(analyzer)
    folder.mkdir(parents=True, exist_ok=True)
    copy.write_bytes(data)
    return copy


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", metavar="name", nargs="*", help="a file on the analyzer, e.g. LNA7.s2p")
    parser.add_argument("--folder", type=pathlib.Path, default=pathlib.Path("."),
                        help="where the copies are saved (default: the folder you are in)")
    parser.add_argument("--address", help="the VISA address of the analyzer, e.g. TCPIP0::192.168.1.1::inst0::INSTR "
                                          "(default: the first instrument that the library lists)")
    parser.add_argument("--visa-library", default="", help="the VISA library file (default: PyVISA finds one)")
    args = parser.parse_args()

    manager = pyvisa.ResourceManager(args.visa_library)
    analyzer = manager.open_resource(args.address or manager.list_resources()[0])
    analyzer.timeout = 10000    # ms
    analyzer.write("*CLS")      # forget earlier errors
    print(analyzer.query("*IDN?").strip())
    if not args.names:
        print(analyzer.query("MMEMory:CATalog?").strip())
    for name in args.names:
        print("Saved", copy_file(analyzer, name, args.folder))


if __name__ == "__main__":
    main()
