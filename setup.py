"""Optional platform accelerator. Pure Python wheel/build remains supported."""
import os
from setuptools import Extension, setup

setup(ext_modules=[] if os.environ.get("REBATECHECK_PURE_PYTHON")=="1" else [
    Extension("rebatecheck._native",["rebatecheck/_native.c"],depends=["rebatecheck/_tokenizer.h", "rebatecheck/_post_span.h",
                      "rebatecheck/_post_match.h"],optional=True)
])
