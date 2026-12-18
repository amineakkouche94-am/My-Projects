# virtual-stm32-control-unit -- build, test and analysis entry points.
#   make host        host simulation (build/host/tcu_sim) + unit tests + libtcu.so
#   make fw          QEMU image (STM32F405 model) + STM32F407 board image
#   make test        unit tests + QEMU scenario tests (pytest)
#   make coverage    unit tests with gcov, report via gcovr
#   make lint        clang-tidy + cppcheck + gcc -fanalyzer + clang-format check
#   make all         everything above

CC        ?= gcc
CROSS     ?= arm-none-eabi-
XCC       := $(CROSS)gcc
OBJDUMP   := $(CROSS)objdump
SIZE      := $(CROSS)size
PYTHON    ?= python3

WARN := -Wall -Wextra -Werror -Wpedantic -Wconversion -Wsign-conversion -Wdouble-promotion -Wshadow \
        -Wfloat-equal -Wcast-qual -Wstrict-prototypes -Wmissing-prototypes -Wundef -Wswitch-enum
# -ffp-contract=off: no fused multiply-add, so host and Cortex-M4F produce bit-identical float results
STD  := -std=c11 -ffp-contract=off

CORE_SRC := tcu_core/src/tcu.c tcu_core/src/tcu_signal.c tcu_core/src/tcu_pi.c tcu_core/src/tcu_protocol.c
APP_SRC  := app/app.c app/vworld.c app/scenarios.c
INC_CORE := -Itcu_core/include
INC_APP  := $(INC_CORE) -Iapp
UNIT_SRC := $(wildcard tests/unit/*.c)

HOST := build/host
FW   := build/fw
COV  := build/cov

.PHONY: report all host fw test test-unit test-qemu coverage lint format format-check clean run-qemu debug-qemu
all: host fw test coverage lint

# ---------------------------------------------------------------- host
host: $(HOST)/tcu_sim $(HOST)/unit_tests $(HOST)/libtcu.so

$(HOST) $(FW) $(COV):
	mkdir -p $@

$(HOST)/tcu_sim: $(CORE_SRC) $(APP_SRC) hal/host/hal_host.c host/tcu_sim.c | $(HOST)
	$(CC) $(STD) $(WARN) -O2 $(INC_APP) -Ihal/host $^ -o $@

$(HOST)/unit_tests: $(CORE_SRC) $(APP_SRC) hal/host/hal_host.c $(UNIT_SRC) | $(HOST)
	$(CC) $(STD) $(WARN) -O2 $(INC_APP) -Ihal/host -Itests/unit $^ -lm -o $@

# shared library of the core alone, for ctypes (P3 SIL harness)
$(HOST)/libtcu.so: $(CORE_SRC) | $(HOST)
	$(CC) $(STD) $(WARN) -O2 -fPIC -shared $(INC_CORE) $^ -o $@

# ---------------------------------------------------------------- firmware
ARCH     := -mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16
FW_INC   := -isystem third_party/cmsis_core -isystem third_party/cmsis_device_f4 -Ifirmware/common -Ihal/stm32f4
FW_CFLAGS = $(ARCH) $(STD) $(WARN) -O2 -g3 -ffreestanding -ffunction-sections -fdata-sections -fstack-usage
FW_LD    := $(ARCH) -nostdlib -nostartfiles -Tfirmware/common/stm32f4_1024k_128k.ld -Wl,--gc-sections
FW_COMMON = $(CORE_SRC) app/app.c hal/stm32f4/stm32f4_periph.c firmware/common/system_stm32f4_min.c \
            firmware/common/libc_min.c

fw: $(FW)/tcu_qemu.elf $(FW)/tcu_f407.elf $(FW)/tcu_core_cm4.a $(FW)/probe_adc_qemu.elf

$(FW)/tcu_qemu.elf: $(FW_COMMON) app/vworld.c app/scenarios.c hal/qemu_f405/hal_qemu.c firmware/main_qemu.c \
                    firmware/common/semihost.c firmware/common/startup_stm32f405_gnu.S | $(FW)
	$(XCC) $(FW_CFLAGS) -DSTM32F405xx $(INC_APP) -Ihal/qemu_f405 $(FW_INC) $(filter %.c %.S,$^) $(FW_LD) \
	  -dumpdir $(FW)/su_qemu- -Wl,-Map=$(FW)/tcu_qemu.map -Wl,--print-memory-usage -lgcc -o $@ > $(FW)/tcu_qemu.memory.txt
	$(OBJDUMP) -d -S $@ > $(FW)/tcu_qemu.lst
	$(SIZE) $@ > $(FW)/tcu_qemu.size.txt

$(FW)/tcu_f407.elf: $(FW_COMMON) hal/stm32f407/hal_f407.c firmware/main_f407.c \
                    firmware/common/startup_stm32f407_gnu.S | $(FW)
	$(XCC) $(FW_CFLAGS) -DSTM32F407xx $(INC_APP) $(FW_INC) $(filter %.c %.S,$^) $(FW_LD) \
	  -dumpdir $(FW)/su_f407- -Wl,-Map=$(FW)/tcu_f407.map -Wl,--print-memory-usage -lgcc -o $@ > $(FW)/tcu_f407.memory.txt
	$(OBJDUMP) -d -S $@ > $(FW)/tcu_f407.lst
	$(SIZE) $@ > $(FW)/tcu_f407.size.txt

# probe image: what QEMU's ADC model returns (evidence for the virtual sensor, docs/simulator-selection.md)
$(FW)/probe_adc_qemu.elf: tcu_core/src/tcu_protocol.c tcu_core/src/tcu_signal.c tcu_core/src/tcu.c \
                          firmware/probe/probe_adc_qemu.c firmware/common/semihost.c firmware/common/system_stm32f4_min.c \
                          firmware/common/libc_min.c firmware/common/startup_stm32f405_gnu.S | $(FW)
	$(XCC) $(FW_CFLAGS) -DSTM32F405xx $(INC_CORE) $(FW_INC) $(filter %.c %.S,$^) $(FW_LD) -dumpdir $(FW)/su_probe- -lgcc -o $@

# portable-core check: the core alone, cross-compiled without any MCU header on the include path
$(FW)/tcu_core_cm4.a: $(CORE_SRC) | $(FW)
	mkdir -p $(FW)/core_obj
	for f in $(CORE_SRC); do $(XCC) $(ARCH) $(STD) $(WARN) -O2 -ffreestanding $(INC_CORE) -c $$f \
	  -o $(FW)/core_obj/$$(basename $$f .c).o || exit 1; done
	$(CROSS)ar rcs $@ $(FW)/core_obj/*.o
	$(SIZE) -t $@ > $(FW)/tcu_core_cm4.size.txt

# ---------------------------------------------------------------- interactive QEMU
QEMU_RUN = qemu-system-arm -M netduinoplus2 -nographic -monitor none \
  -semihosting-config enable=on,target=native,arg=tcu,arg=interactive -serial null -serial stdio -kernel $(FW)/tcu_qemu.elf
run-qemu: $(FW)/tcu_qemu.elf   ## firmware in QEMU; type START, SP 50.5, STATUS, STOP, each ended by Ctrl-J (LF); Ctrl-A X quits
	$(QEMU_RUN)
debug-qemu: $(FW)/tcu_qemu.elf ## same, halted at reset with a gdbstub on :1234 (gdb-multiarch $(FW)/tcu_qemu.elf)
	$(QEMU_RUN) -s -S

# ---------------------------------------------------------------- tests
test: test-unit test-qemu
test-unit: $(HOST)/unit_tests
	$(HOST)/unit_tests

test-qemu: fw $(HOST)/tcu_sim
	$(PYTHON) -m pytest -q tests

coverage: | $(COV)
	$(CC) $(STD) $(WARN) -O0 --coverage $(INC_APP) -Ihal/host -Itests/unit $(CORE_SRC) $(APP_SRC) \
	  hal/host/hal_host.c $(UNIT_SRC) -lm -o $(COV)/unit_tests
	cd $(COV) && ./unit_tests > unit_tests.txt
	gcovr --root . --object-directory $(COV) --filter tcu_core/src --filter app/app.c \
	  --txt $(COV)/coverage.txt --txt-metric branch --print-summary | tee $(COV)/coverage_summary.txt
	gcovr --root . --object-directory $(COV) --filter tcu_core/src --filter app/app.c --txt $(COV)/coverage_lines.txt
	mkdir -p $(COV)/html
	gcovr --root . --object-directory $(COV) --filter tcu_core/src --filter app/app.c \
	  --html-details $(COV)/html/index.html --html-title "TCU core: unit-test coverage"

# ---------------------------------------------------------------- static analysis and format
LINT_SRC := $(CORE_SRC) $(APP_SRC) hal/host/hal_host.c host/tcu_sim.c
lint:
	clang-tidy --quiet $(LINT_SRC) -- $(STD) $(INC_APP) -Ihal/host
	cppcheck --std=c11 --enable=warning,style,performance,portability --inline-suppr --error-exitcode=1 \
	  --suppress=missingIncludeSystem --check-level=exhaustive $(INC_APP) -Ihal/host $(LINT_SRC)
	for f in $(CORE_SRC) $(APP_SRC); do $(CC) $(STD) $(WARN) -O2 -fanalyzer $(INC_APP) -Ihal/host -c $$f \
	  -o /dev/null || exit 1; done
	$(MAKE) format-check

FMT_SRC := $(shell find tcu_core app hal host firmware tests/unit -name '*.[ch]' -not -path 'firmware/common/semihost*')
format:
	clang-format -i $(FMT_SRC)
format-check:
	clang-format --dry-run --Werror $(FMT_SRC)

clean:
	rm -rf build

report:
	cd report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
