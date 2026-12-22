"""Step 4: compile the PDF from the texts and figures in build/LANG/.

Usage: render.py LANG OUTPUT
"""
import sys

import typst

from common import ROOT

if __name__ == "__main__":
    lang, output = sys.argv[1:]
    typst.compile(str(ROOT / "template/cheatsheet.typ"), output=output, root=str(ROOT),
                  font_paths=[str(ROOT / "fonts")], ignore_system_fonts=True, sys_inputs={"lang": lang})
