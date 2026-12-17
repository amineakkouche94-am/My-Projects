/* stm32f407vg.ld -- GNU ld script for STM32F407VGTx (memory map from RM0090 / DS8626).
 * Written for this repository (MIT). Same target memory as the original Keil project:
 *   Flash 1 MB @ 0x08000000, SRAM 128 KB @ 0x20000000 (SRAM1 112 KB + SRAM2 16 KB, contiguous),
 *   CCM data RAM 64 KB @ 0x10000000 (data only, not reachable by DMA). */
ENTRY(Reset_Handler)

MEMORY
{
  FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 1024K
  SRAM  (rwx) : ORIGIN = 0x20000000, LENGTH = 128K
  CCMRAM (rw) : ORIGIN = 0x10000000, LENGTH = 64K
}

SECTIONS
{
  .isr_vector : { KEEP(*(.isr_vector)) } > FLASH          /* must be at 0x08000000 (aliased to 0 at boot) */

  .text : ALIGN(4)
  {
    *(.text.Reset_Handler)
    *(.text*)
    *(.glue_7) *(.glue_7t)
    KEEP(*(.init)) KEEP(*(.fini))
  } > FLASH

  .rodata : ALIGN(4) { *(.rodata*) } > FLASH

  .ARM.exidx : { __exidx_start = .; *(.ARM.exidx* .gnu.linkonce.armexidx.*) __exidx_end = .; } > FLASH

  _sidata = LOADADDR(.data);
  .data : ALIGN(4) { _sdata = .; *(.data*) . = ALIGN(4); _edata = .; } > SRAM AT > FLASH

  .bss (NOLOAD) : ALIGN(4) { _sbss = .; *(.bss*) *(COMMON) . = ALIGN(4); _ebss = .; } > SRAM

  .heap (NOLOAD) : ALIGN(8) { KEEP(*(.heap)) } > SRAM
  .stack (NOLOAD) : ALIGN(8) { KEEP(*(.stack)) } > SRAM

  .ccmram (NOLOAD) : ALIGN(4) { *(.ccmram*) } > CCMRAM

  ASSERT(__Vectors == ORIGIN(FLASH), "vector table must start at the beginning of flash")
  ASSERT(_ebss + SIZEOF(.heap) + SIZEOF(.stack) <= ORIGIN(SRAM) + LENGTH(SRAM), "SRAM overflow")
}
