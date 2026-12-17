# arm-cortex-m4-stm32f407 — build and verify everything (GNU/Linux)
# Requires: arm-none-eabi-gcc (13.x), qemu-system-arm (8.x), gcc, python3 + pytest + unicorn
.PHONY: all firmware test report manifest
all: firmware test manifest
firmware:
	$(MAKE) -C firmware all sizes
test: firmware
	python3 -m pytest -q | tee results/pytest.txt
manifest:
	python3 scripts/write_manifest.py
report:
	cd report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
