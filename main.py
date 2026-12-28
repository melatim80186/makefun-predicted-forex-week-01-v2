#!/usr/bin/env python3
"""Sandbox entrypoint: copy the bind receipt to the output directory.

Runs offline in the make.fun sandbox. The live bot is bot.py, run by the
entrant on their own machine against predicted.gg.
"""
import os
import shutil


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "PREDICTED.json")
    shutil.copyfile(src, os.path.join(out_dir, "PREDICTED.json"))
    print("PREDICTED.json copied to", out_dir)


if __name__ == "__main__":
    main()
