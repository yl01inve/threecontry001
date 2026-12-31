# Game Boy (DMG) build for threecontry001.
#
# Requirements:
#   * GBDK-2020 4.6.0 at /opt/gbdk (or set GBDK_HOME)
#   * python3 with numpy + Pillow
#   * pyboy (only for `make verify`)
#
# Outputs:
#   build/threecontry001.gb   (and a copy at ../threecontry001.gb)

GBDK_HOME ?= /opt/gbdk
PYTHON ?= python3
ROM := ../threecontry001.gb

export GBDK_HOME

.PHONY: all rom web verify clean

all: rom

rom:
	$(PYTHON) tools/build_gb.py

# Refresh the GitHub Pages site in ../docs (HTML, emulator, ROM, previews).
web: rom
	cp web/index.html ../docs/index.html
	cp web/wasmboy.wasm.umd.js web/wasmboy-LICENSE.txt ../docs/
	cp $(ROM) ../docs/threecontry001.gb
	for f in 01_title.png 05_quiz.png 07_map.png 17_msg_win.png; do \
	  if [ -f ../verify/gb/$$f ]; then cp ../verify/gb/$$f ../docs/$$f; fi; \
	done

verify: rom
	$(PYTHON) tools/verify_gb.py --shots-dir ../verify/gb

clean:
	rm -rf build $(ROM)
