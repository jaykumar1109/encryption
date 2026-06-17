# setup.py
# Use this script to compile receiver_daemon.py into a compiled .so file.
# Run this on the Raspberry Pi: python3 setup.py build_ext --inplace

from setuptools import setup
from Cython.Build import cythonize

setup(
    name="receiver_daemon",
    ext_modules=cythonize(
        "receiver_daemon.py",
        compiler_directives={'language_level': "3"}
    ),
)
