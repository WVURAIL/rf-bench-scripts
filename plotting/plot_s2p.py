import numpy as np
import matplotlib.pyplot as plt
import glob
import skrf.plotting as skplt
import skrf as rf
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('-label', '--plt_label', nargs = '+', action = 'store', type = str, default = None, help = 'Name for the plot legend. Without it, the legend has the filename')
parser.add_argument('-f', '--filename', action = 'store', type = str , required = True, help = 'The .s2p file to plot. The plot is saved beside it as a pdf.')
parser.add_argument('-freq', '--set_freq', nargs = '+', action = 'store', type = float, default = None, help = 'Sets the minimum and maximum x values that are plotted. List them without quotes or parentheses and do not separate them with commas, e.g. -freq 400000000 800000000')
parser.add_argument('-db', '--set_db_scale', nargs = '+', action = 'store', type = float, default = None, help = 'Sets the minimum and maximum dB values that are plotted. List them without quotes or parentheses and do not separate them with commas, e.g. -db -20 20')
args = parser.parse_args()


def plot_file(filename, label = None):
    n = rf.Network(filename)
    if label is not None :
        n.name = label
    n.plot_s_db()




#-----------------------------------------------------------------------------------------------------------------

if __name__ == "__main__":
    plt_label = args.plt_label
    freq_lim = args.set_freq
    db_lim = args.set_db_scale
    print(freq_lim)
    print(db_lim)
    meas_filename = args.filename
    plot_file(meas_filename, ' '.join(plt_label) if plt_label else None)
    if freq_lim:
        plt.xlim(freq_lim[0], freq_lim[1])
    if db_lim:
        plt.ylim(db_lim[0], db_lim[1])
    plt.savefig( meas_filename+'.pdf' )