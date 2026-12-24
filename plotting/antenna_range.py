"""Plot the S11 and the antenna patterns (S21) of a .mat file from an antenna range."""
import argparse

import matplotlib.pyplot as plt
import numpy as np
from scipy.io import loadmat
from skrf.plotting import plot_smith

START, STOP = 0.4, 0.8      # GHz, the limits of the zoomed S11 plot and of the patterns that are drawn together
CENTER = 0.75               # GHz, the frequency of the single pattern


def load_range_data(filename):
    """Return the frequencies in GHz, the angles in radians, S11, and S21 in dB."""
    mat = loadmat(filename + '.mat')
    return mat['frequency'][0], np.radians(mat['degree'][0]), mat['S11'][0], 20 * np.log10(mat['S21'])


def save(name):
    plt.savefig(name, dpi=300)
    plt.clf()


def plot_s11(filename, freq, s11):
    """Plot S11 on a Smith chart from 0.5 to 1.5 GHz, and in dB: at all frequencies, and zoomed in."""
    plot_smith(s11[(freq > 0.5) & (freq < 1.5)], title=filename, label='S11')
    plt.axis([-1, 1, -1, 1])
    save(filename + '_s11_smith.pdf')

    for zoom in False, True:
        plt.plot(freq, 20 * np.log10(np.abs(s11)))
        plt.xlabel('frequency (GHz)')
        plt.ylabel('S11 (dB)')
        if zoom:
            plt.xlim(START, STOP)
            plt.ylim(-20, 0)
        else:
            plt.title('Return Loss')
        save(filename + ('_s11_plot_zoom.pdf' if zoom else '_s11_plot.pdf'))


def draw_pattern(angle, s21, label=None):
    """Draw one pattern from -30 to 10 dB. Everything below -30 dB is in the center."""
    plt.polar(angle, np.maximum(s21 + 30, 0), label=label)
    plt.rgrids(range(5, 45, 5), [str(db) for db in range(-25, 15, 5)])


def plot_patterns(filename, freq, angle, s21):
    """Plot the pattern at the center frequency, and the patterns at every 0.1 GHz together."""
    def first_above(f):
        return np.where(freq > f)[0][0]

    center = first_above(CENTER)
    print('Frequency of the single pattern:', freq[center], 'GHz')
    print('Highest S21 in it:', s21[:, center].max(), 'dB')
    draw_pattern(angle, s21[:, center])
    save(f'{filename}_{freq[center]:.3f}GHz_s21_pattern.pdf')

    for f in np.arange(START, STOP + 0.05, 0.1):
        i = first_above(f)
        draw_pattern(angle, s21[:, i], label=str(freq[i])[:3] + 'GHz')
    plt.legend(loc=(1, -0.1))
    save(f'{filename}_{START}-{STOP}GHz_s21_pattern_all.pdf')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('filename', help='the .mat file, without .mat. The plots are saved next to it')
    filename = parser.parse_args().filename

    freq, angle, s11, s21 = load_range_data(filename)
    plot_s11(filename, freq, s11)
    plot_patterns(filename, freq, angle, s21)
