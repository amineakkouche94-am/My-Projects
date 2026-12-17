PY ?= python3
.PHONY: all test demo check benchmark benchmark-full mutation package figures manifest report clean-build

all: test demo check mutation package figures manifest   ## everything except the benchmark (about 1 min) and the report

test:                    ## the 73 unittest checks (stdlib only; the renderer test needs Matplotlib)
	$(PY) -m unittest discover -s tests -v 2>&1 | tee results/unittest.txt

demo:                    ## integrated application on the bundled CSV (charts in results/demo)
	$(PY) examples/demo.py --save results/demo | tee results/demo/demo_console.txt

check:                   ## demo numbers versus the values printed in the companion book
	$(PY) scripts/check_against_book.py --out results/book_check.md

benchmark:               ## standard profile, n = 10^2 ... 10^5 (about 1 min)
	$(PY) benchmarks/benchmark.py --out-dir results/benchmark | tee results/benchmark/benchmark_console.txt

benchmark-full:          ## adds n = 10^6 for the fast methods (several minutes)
	$(PY) benchmarks/benchmark.py --full --out-dir results/benchmark_full | tee results/benchmark_full/benchmark_console.txt

mutation:                ## inject faults into the library: every mutant must make the suite fail
	$(PY) scripts/mutation_check.py | tee results/mutation_check.txt

package:                 ## build a wheel, install it in a fresh venv, run the tests against it
	bash scripts/package_check.sh | tee results/package_check.txt

figures:                 ## report figures from results/
	$(PY) scripts/make_figures.py

manifest:
	$(PY) scripts/write_manifest.py

report:
	cd report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

clean-build:
	rm -rf build dist mininum.egg-info
