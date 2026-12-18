# fpga-fir-uart — reproducible build of every verification artefact (GNU/Linux)
# Requirements: GHDL >= 4 (VHDL-2008), Python >= 3.10 + pytest + matplotlib,
#               Yosys + ghdl-yosys-plugin (synth target), XeLaTeX + latexmk (report target)
.PHONY: all vectors test sim sim-full mutation synth xdc figures report clean-build help

all: vectors test sim mutation synth xdc figures

help:
	@echo "make vectors|test|sim|sim-full|mutation|synth|xdc|figures|report|all"

vectors:                     ## regenerate testbench vectors from the golden model
	python3 scripts/gen_vectors.py

test:                        ## Python unit tests of the golden model and static checks
	python3 -m pytest -q

sim:                         ## all GHDL testbenches (exhaustive test in quick mode)
	scripts/run_sim.sh

sim-full:                    ## exhaustive test over all 16,777,216 tap combinations (~30 min)
	scripts/run_sim.sh --full tb_da_exhaustive

mutation:                    ## fault injection: every mutant must be detected
	scripts/mutation_check.sh

synth:                       ## Yosys: multiplier check + generic and xc7 mapping (estimate)
	scripts/synth.sh

xdc:                         ## pin constraints vs top-level ports and Digilent master
	python3 scripts/check_xdc.py

figures:                     ## GTKWave captures, Yosys schematic, Octave frequency response
	scripts/figures.sh

report:                      ## LaTeX report (XeLaTeX)
	cd report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

clean-build:
	rm -rf build/work-obj08.cf build/synth build/mutants
