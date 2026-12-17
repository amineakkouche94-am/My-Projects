# embedded-sil-validation: builds the vendored controller core as a shared library for the Python harness.
CC      ?= gcc
WARN    := -Wall -Wextra -Werror -Wpedantic -Wconversion -Wsign-conversion -Wdouble-promotion -Wshadow \
           -Wfloat-equal -Wcast-qual -Wstrict-prototypes -Wmissing-prototypes -Wundef -Wswitch-enum
# -ffp-contract=off: same rounding as the P2 firmware builds (no fused multiply-add), see docs/design-decisions.md
CFLAGS  := -std=c11 -O2 -fPIC -ffp-contract=off $(WARN)
CORE    := vendor/tcu_core/src/tcu.c vendor/tcu_core/src/tcu_signal.c vendor/tcu_core/src/tcu_pi.c \
           vendor/tcu_core/src/tcu_protocol.c
LIB     := build/libtcu_sil.so
PY      ?= python3

.PHONY: all lib test results sensitivity report lint clean
all: lib test

lib: $(LIB)
$(LIB): $(CORE) shim/sil_layout.c vendor/tcu_core/include/tcu.h | build
	$(CC) $(CFLAGS) -Ivendor/tcu_core/include -shared $(CORE) shim/sil_layout.c -lm -o $@

build:
	mkdir -p build

test: lib
	$(PY) -m pytest -q tests

results: lib
	./scripts/collect_results.sh

sensitivity: lib
	$(PY) -m sil sensitivity

report:
	cd report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex

lint:
	ruff check .
	cppcheck --quiet --error-exitcode=1 --enable=warning,style,performance,portability --std=c11 \
	  -Ivendor/tcu_core/include shim/sil_layout.c
	$(CC) -std=c11 -fsyntax-only -Wall -Wextra -Werror -Wpedantic -Wconversion -Ivendor/tcu_core/include \
	  $(CORE) shim/sil_layout.c

clean:
	rm -rf build
