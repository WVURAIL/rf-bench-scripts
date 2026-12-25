"""Measure the four S-parameters of an amplifier or another two-port device with a Keysight FieldFox.

Pranav Sanghavi and Joseph Shepard wrote it in 2021.

For NA mode:
Reverse measurements are available ONLY with the full S-parameter option.

S11 - Forward reflection measurement
S21 - Forward transmission measurement
S12 - Reverse transmission
S22 - Reverse reflection
"""
import argparse
import os
import time

import matplotlib.pyplot as plt
import numpy as np
import pyvisa as visa
import skrf as rf

VNA = None          # the analyzer. initialize_network_analyzer() sets it
PLOT_DIR = "."      # where measure_s_parameter() saves plots


def set_freq_lims(start, stop):
    """Set the frequency limits of the measurement, in Hz.

    http://na.support.keysight.com/pna/help/latest/Programming/GP-IB_Command_Finder/Sense/Frequency.htm
    """
    VNA.write('SENSe:FREQuency:STARt ' + str(start))
    VNA.write('SENSe:FREQuency:STOp ' + str(stop))


def check_power_mode():
    """Print the power mode."""
    print(f"Current Output power is {VNA.query('SOURce:POWer:ALC:MODE?')}")


def set_power_mode(output_power, nominal_power=-15):
    """Set the power to "HIGH", "LOW" or "MAN". With "MAN", nominal_power is the source power in dBm.

    N9912A: 0 to -31 dB in 1 dB steps
    N9923A: 0 to -47 dB in .5 dB steps
    All other models: power level from +3 to -45 dBm in .1 dB steps
    """
    print(f"Setting output power to {output_power}")
    VNA.write('SOURce:POWer:ALC:MODE ' + str(output_power))
    check_power_mode()
    if str(output_power) == "MAN":
        print(f"Setting nominal power/attenuation level {nominal_power}")
        VNA.write('SOURce:POWer ' + str(nominal_power))


def read_trace():
    """Return the numbers that the analyzer shows, in the format that is set."""
    # http://na.support.keysight.com/pna/help/latest/Programming/GP-IB_Command_Finder/Calculate/Data.htm
    return np.array([float(value) for value in VNA.query('CALCulate:DATA:FDaTa?').split(',')])


def measure_s_parameter(measurement, serial_num, start_freq, stop_freq, output_power, nominal_power=-15, plot=False):
    """Measure one S-parameter, such as "S21", between two frequencies in Hz.

    Returns the magnitude in dB, and the complex values. With plot=True, it also saves a plot in PLOT_DIR.
    """
    print("setting frequency limits")
    set_freq_lims(start_freq, stop_freq)
    check_power_mode()

    set_power_mode(output_power, nominal_power)
    print(f"Measuring {measurement} with Output mode {output_power}")
    # http://na.support.keysight.com/pna/help/latest/Programming/GP-IB_Command_Finder/Calculate/Parameter.htm
    VNA.write(':CALCulate:PARameter1:DEFine ' + measurement)
    # http://na.support.keysight.com/pna/help/latest/Programming/GP-IB_Command_Finder/Calculate/Format_Calc.htm
    VNA.write(':CALCulate:SELected:FORMat MLOGarithmic')
    time.sleep(1)
    # Fit the scale on the screen of the analyzer
    # http://na.support.keysight.com/pna/help/latest/Programming/GP-IB_Command_Finder/Display.htm#yauto
    VNA.write(':DISPlay:WINDow:TRACe:Y:SCALe:AUTO')
    data = read_trace()
    print(f"DONE measuring {measurement}")

    if plot:
        plt.figure()
        plt.plot(np.linspace(start_freq/1e6, stop_freq/1e6, data.shape[-1]), data)
        plt.xlabel("MHz")
        plt.ylabel("dB")
        plt.title(f"{measurement}_{serial_num}")
        plt.savefig(os.path.join(PLOT_DIR, f"{measurement}_{serial_num}.png"))
        plt.close()

    VNA.write(':CALCulate:SELected:FORMat REAL')
    time.sleep(1)
    real = read_trace()
    VNA.write(':CALCulate:SELected:FORMat IMAG')
    time.sleep(1)
    imag = read_trace()
    return data, real + 1j * imag


def initialize_network_analyzer(visa_lib=None, address=None):
    """Connect to the analyzer and set it to network analyzer (NA) mode."""
    global VNA
    rm = visa.ResourceManager(visa_lib) if visa_lib else visa.ResourceManager()
    print(rm.list_resources())
    VNA = rm.open_resource(address or rm.list_resources()[0])
    VNA.write('*IDN?')
    print(VNA.read())
    VNA.timeout = 10000     # ms

    # print the modes that are installed on this analyzer
    print(VNA.query('INSTrument:CATalog?'))
    VNA.write('INST "NA";*OPC?')
    if VNA.read()[0] == '1':
        print("Successfully set NA mode")


def execute_measurement(args):
    """Ask for one device after another, and save an .s2p file for each."""
    global PLOT_DIR
    PLOT_DIR = os.path.join(args.folder, "S_Plots")
    touchstone_dir = os.path.join(args.folder, "Touchstone_Files")
    os.makedirs(touchstone_dir, exist_ok=True)
    if args.plot:
        os.makedirs(PLOT_DIR, exist_ok=True)

    keep_measuring = True
    while keep_measuring:
        con = input("Please Connect the VNA and ensure it is powered on! Once connected press y: ")
        if con == 'y':
            initialize_network_analyzer(args.visa_library, args.address)
            set_freq_lims(args.start, args.stop)

            serial_num = input("Please Enter Device Serial Number: ").strip()
            while not serial_num or "/" in serial_num or "\\" in serial_num:
                serial_num = input("The number is part of a file name. Please enter one without / or \\: ").strip()
            input("Please Connect VNA to Device! Press Enter when Finished: ")
            raw = {}
            for m in ("S11", "S12", "S21", "S22"):
                _, raw[m] = measure_s_parameter(m, serial_num, args.start, args.stop, "LOW", plot=args.plot)

            s = np.zeros((len(raw["S11"]), 2, 2), dtype=complex)
            s[:, 0, 0] = raw["S11"]
            s[:, 0, 1] = raw["S12"]
            s[:, 1, 0] = raw["S21"]
            s[:, 1, 1] = raw["S22"]
            f = np.linspace(args.start, args.stop, len(s))
            nw = rf.Network(name=serial_num, s=s, frequency=f, z0=50)
            nw.write_touchstone(filename=serial_num, dir=touchstone_dir)
        keep_measuring = input("Finished? Press 0. Test another Device? Press 1 : ") == '1'
    print("Measurement Done!")


def main():
    parser = argparse.ArgumentParser(description="Measure the four S-parameters of a two-port device with a Keysight network analyzer.")
    parser.add_argument("--folder", default="C:\\Users\\RadioLab\\Desktop\\Testing\\",
                        help="where the results are saved (default: %(default)s)")
    parser.add_argument("--start", type=float, default=1e7, help="start frequency in Hz (default: %(default)g)")
    parser.add_argument("--stop", type=float, default=2e9, help="stop frequency in Hz (default: %(default)g)")
    parser.add_argument("--plot", action="store_true", help="also save a plot of each S-parameter in dB")
    parser.add_argument("--address", help="the VISA address of the analyzer, e.g. TCPIP0::192.168.1.1::inst0::INSTR "
                                          "(default: the first instrument that the library lists)")
    parser.add_argument("--visa-library", help="the VISA library file (default: PyVISA finds one)")
    args = parser.parse_args()
    if args.start > args.stop:
        parser.error("the start frequency is higher than the stop frequency")
    execute_measurement(args)


if __name__ == "__main__":
    main()
