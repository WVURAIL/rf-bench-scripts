# keysight-vna-control (copy)
Scripts to control and extract data from a Keysight Network Analyser

Currently only supports Windows

## Python dependencies

Python 3.12 or newer, with these minimum package versions:

```
matplotlib>=3.8
numpy>=1.26
PyVISA>=1.14
scikit-rf>=0.30
```

The scripts were checked with these minimum versions and with matplotlib 3.11, numpy 2.5, PyVISA 1.16 and scikit-rf 2.3.

## Install Keysight libraries 

Can be downloaded and installed from [here](https://www.keysight.com/us/en/lib/software-detail/computer-software/io-libraries-suite-downloads-2175637.html) 

In the scripts edit  path to the appropraite library file

```
VISA_LIB_FILE_PATH = "C:\\Windows\\System32\\visa64.dll"
```
## Current scripts 

- `measure_s11.py`
- `measure_two_port_s_parameters.py`
- 
## Usage

Edit the parent directory where files and plots will be stored:
```
PARENT_DIR = "C:\\Users\\username\\Desktop\\workingdirectory\\"
```
Run script:
```
python ./measure_two_port_s_parameters
```

### TODO 
- linux support
