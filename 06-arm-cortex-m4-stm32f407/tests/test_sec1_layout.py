"""Section 1: project skeleton (startup, vector table, memory map) checked on the linked ELF."""
import re
import struct

from elfutil import FW, ROOT, flash_image, sections, symbols

ELF = FW / "sec1_lab1.elf"


def test_vector_table_at_flash_start(tmp_path):
    syms, img = symbols(ELF), flash_image(ELF, tmp_path)
    sp0, reset = struct.unpack_from("<II", img, 0)
    assert syms["__Vectors"] == 0x08000000
    assert sp0 == syms["__initial_sp"]                       # word 0: initial MSP
    assert reset == syms["Reset_Handler"] | 1                # word 1: reset vector, Thumb bit set
    assert 0x20000000 <= sp0 <= 0x20020000


def test_vector_table_size_matches_device():
    secs = sections(ELF)
    assert secs[".isr_vector"] == (0x08000000, 392)          # 16 system + 82 IRQ entries x 4 bytes


def test_stack_and_heap_sizes():
    secs = sections(ELF)
    assert secs[".stack"][1] == 0x400 and secs[".heap"][1] == 0x200   # same as the original Keil startup
    syms = symbols(ELF)
    assert syms["__initial_sp"] - syms["__stack_limit"] == 0x400 if "__stack_limit" in syms else True


def test_memory_regions_in_linker_script():
    ld = (ROOT / "firmware/common/stm32f407vg.ld").read_text()
    assert re.search(r"FLASH \(rx\)\s*:\s*ORIGIN = 0x08000000, LENGTH = 1024K", ld)
    assert re.search(r"SRAM\s+\(rwx\) : ORIGIN = 0x20000000, LENGTH = 128K", ld)
    assert re.search(r"CCMRAM \(rw\) : ORIGIN = 0x10000000, LENGTH = 64K", ld)


def test_pure_asm_lab_skips_systeminit():
    syms = symbols(ELF)
    assert "SystemInit" not in syms                          # built with PURE_ASM_LAB
    assert "SystemInit" in symbols(FW / "sec2_lab2.elf")


def test_footprint_record():
    secs = sections(ELF)
    code = secs[".text"][1]
    ro = secs[".isr_vector"][1] + secs.get(".rodata", (0, 0))[1]
    zi = secs[".bss"][1] + secs[".heap"][1] + secs[".stack"][1]
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "sec1_footprint.txt").write_text(
        "GNU build of sec1_lab1.elf (arm-none-eabi-gcc 13.2)\n"
        f"code(.text)={code} ro(.isr_vector+.rodata)={ro} rw(.data)={secs.get('.data', (0, 0))[1]} zi(.bss+.heap+.stack)={zi}\n"
        "Original Keil uVision 5 Lab1 values (as recorded in the lab report):\n"
        "code=144 ro-data=412 rw-data=0 zi-data=1536\n")
    assert zi == 1536 + secs[".bss"][1] and ro == 392
