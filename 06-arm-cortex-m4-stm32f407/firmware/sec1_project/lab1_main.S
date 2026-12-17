/* lab1_main.S -- Section 1 "first project": a pure-assembly main. It follows the flow of the original
 * Lab 1: reset -> Reset_Handler -> main, registers, a store to SRAM and an endless loop. Built with -DPURE_ASM_LAB, so Reset_Handler does not
 * call SystemInit (the original lab commented those lines out). With -DQEMU_EXIT the program ends with a
 * semihosting exit so that the emulator run terminates and reports the result. */
    .syntax unified
    .cpu cortex-m4
    .thumb
    .text
    .global main
    .type main, %function
    .thumb_func
main:
    movs  r0, #0                @ sum
    movs  r1, #10               @ counter
1:  adds  r0, r0, r1            @ sum += counter
    subs  r1, r1, #1
    bne   1b                    @ sum = 55 = 0x37
    ldr   r2, =result
    str   r0, [r2]              @ result in SRAM (.bss)
#ifdef QEMU_EXIT
    ldr   r3, =55
    subs  r0, r0, r3            @ exit code 0 if the sum is right
    ldr   r1, =exit_block
    str   r0, [r1, #4]
    movs  r0, #0x20             @ SYS_EXIT_EXTENDED
    bkpt  0xAB
#endif
2:  b     2b
    .ltorg
    .size main, . - main

    .bss
    .align 2
    .global result
result: .space 4
#ifdef QEMU_EXIT
    .data
    .align 2
exit_block: .word 0x20026, 0
#endif
