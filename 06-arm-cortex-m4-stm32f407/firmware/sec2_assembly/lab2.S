/* lab2.S -- Section 2 (ARM architecture) exercises as AAPCS-callable Thumb-2 functions.
 * Topics of the original lab report (Keil, armasm syntax) and re-implemented here in GNU
 * syntax: immediate and literal-pool loads, little-endian memory, LDR/LDRB/LDRH/LDRSH/LDRSB,
 * offset / pre-indexed / post-indexed addressing, APSR flags, conditional execution (IT blocks),
 * BL and LR, leaf and non-leaf subroutines, PUSH/POP, nested calls and stack depth.
 * Every function is called by firmware/sec2_assembly/main.c (QEMU) and by tests/test_sec2_unicorn.py
 * (Unicorn) with independent expected values. */
    .syntax unified
    .cpu cortex-m4
    .thumb
    .text

/* void lab_loads(uint32_t out[6]) : the different ways to put a constant in a register */
    .global lab_loads
    .type lab_loads, %function
    .thumb_func
lab_loads:
    movs  r1, #0x7F                 @ 16-bit encoding, 8-bit immediate
    str   r1, [r0, #0]
    mov.w r1, #0x00FF00FF           @ Thumb-2 "modified immediate" (byte pattern 0x00XY00XY)
    str   r1, [r0, #4]
    movw  r1, #0xBEEF               @ 16-bit immediate, upper half cleared
    str   r1, [r0, #8]
    movw  r1, #0xBEEF               @ MOVW + MOVT build any 32-bit constant in two instructions
    movt  r1, #0xDEAD
    str   r1, [r0, #12]
    ldr   r1, =0x12345678           @ pseudo-instruction -> PC-relative load from the literal pool
    str   r1, [r0, #16]
    mvn   r1, #0                    @ bitwise NOT of 0
    str   r1, [r0, #20]
    bx    lr
    .ltorg                          @ literal pool placed here, within reach of the LDR above
    .size lab_loads, . - lab_loads

/* void lab_endian(uint32_t out[7], uint8_t *scratch) : byte order and sign extension */
    .global lab_endian
    .type lab_endian, %function
    .thumb_func
lab_endian:
    ldr   r2, =0x11223344
    str   r2, [r1, #0]              @ memory: 44 33 22 11 (little endian)
    movw  r2, #0x8001
    strh  r2, [r1, #4]              @ memory: 01 80
    movs  r2, #0x80
    strb  r2, [r1, #6]              @ memory: 80
    ldrb  r2, [r1, #0]              @ lowest address = least significant byte -> 0x44
    str   r2, [r0, #0]
    ldrb  r2, [r1, #3]              @ -> 0x11
    str   r2, [r0, #4]
    ldrh  r2, [r1, #0]              @ -> 0x3344
    str   r2, [r0, #8]
    ldrh  r2, [r1, #2]              @ -> 0x1122
    str   r2, [r0, #12]
    ldrsh r2, [r1, #4]              @ 0x8001 sign-extended -> 0xFFFF8001
    str   r2, [r0, #16]
    ldrsb r2, [r1, #6]              @ 0x80 sign-extended -> 0xFFFFFF80
    str   r2, [r0, #20]
    ldr   r2, [r1, #0]              @ whole word -> 0x11223344
    str   r2, [r0, #24]
    bx    lr
    .ltorg
    .size lab_endian, . - lab_endian

/* uint32_t lab_sum_post(const uint32_t *a, uint32_t n) : post-indexed  LDR r2, [r0], #4 */
    .global lab_sum_post
    .type lab_sum_post, %function
    .thumb_func
lab_sum_post:
    movs  r3, #0
    cbz   r1, 2f
1:  ldr   r2, [r0], #4              @ load a[i], then r0 += 4
    add   r3, r3, r2
    subs  r1, r1, #1
    bne   1b
2:  mov   r0, r3
    bx    lr
    .size lab_sum_post, . - lab_sum_post

/* uint32_t lab_sum_pre(const uint32_t *a, uint32_t n) : pre-indexed with write-back  LDR r2, [r0, #4]! */
    .global lab_sum_pre
    .type lab_sum_pre, %function
    .thumb_func
lab_sum_pre:
    movs  r3, #0
    cbz   r1, 2f
    subs  r0, r0, #4                @ start one element before the array
1:  ldr   r2, [r0, #4]!             @ r0 += 4, then load
    add   r3, r3, r2
    subs  r1, r1, #1
    bne   1b
2:  mov   r0, r3
    bx    lr
    .size lab_sum_pre, . - lab_sum_pre

/* uint32_t lab_offset_third(const uint32_t *a) : immediate offset, base unchanged  LDR r0, [r0, #8] */
    .global lab_offset_third
    .type lab_offset_third, %function
    .thumb_func
lab_offset_third:
    ldr   r0, [r0, #8]
    bx    lr
    .size lab_offset_third, . - lab_offset_third

/* uint32_t lab_flags_add(uint32_t a, uint32_t b) : returns APSR after ADDS (N Z C V in bits 31..28) */
    .global lab_flags_add
    .type lab_flags_add, %function
    .thumb_func
lab_flags_add:
    adds  r0, r0, r1
    mrs   r0, apsr
    bx    lr
    .size lab_flags_add, . - lab_flags_add

/* uint32_t lab_flags_sub(uint32_t a, uint32_t b) : returns APSR after SUBS (C = NOT borrow) */
    .global lab_flags_sub
    .type lab_flags_sub, %function
    .thumb_func
lab_flags_sub:
    subs  r0, r0, r1
    mrs   r0, apsr
    bx    lr
    .size lab_flags_sub, . - lab_flags_sub

/* int32_t lab_max(int32_t a, int32_t b) : signed maximum with one IT instruction */
    .global lab_max
    .type lab_max, %function
    .thumb_func
lab_max:
    cmp   r0, r1
    it    lt                        @ signed less-than: N != V
    movlt r0, r1
    bx    lr
    .size lab_max, . - lab_max

/* uint32_t lab_umax(uint32_t a, uint32_t b) : unsigned maximum (condition LO = C clear) */
    .global lab_umax
    .type lab_umax, %function
    .thumb_func
lab_umax:
    cmp   r0, r1
    it    lo
    movlo r0, r1
    bx    lr
    .size lab_umax, . - lab_umax

/* int32_t lab_abs(int32_t x) */
    .global lab_abs
    .type lab_abs, %function
    .thumb_func
lab_abs:
    cmp   r0, #0
    it    mi
    rsbmi r0, r0, #0
    bx    lr
    .size lab_abs, . - lab_abs

/* uint32_t lab_clamp_u8(int32_t x) : 0 if x < 0, 255 if x > 255, else x (IT-THEN-ELSE blocks) */
    .global lab_clamp_u8
    .type lab_clamp_u8, %function
    .thumb_func
lab_clamp_u8:
    cmp   r0, #0
    it    lt
    movlt r0, #0
    cmp   r0, #255
    it    gt
    movgt r0, #255
    bx    lr
    .size lab_clamp_u8, . - lab_clamp_u8

/* uint32_t lab_leaf(uint32_t x) : x*x + 1 ; leaf function, no stack, returns with BX LR */
    .global lab_leaf
    .type lab_leaf, %function
    .thumb_func
lab_leaf:
    mul   r0, r0, r0
    adds  r0, r0, #1
    bx    lr
    .size lab_leaf, . - lab_leaf

/* uint32_t lab_nonleaf(uint32_t x) : leaf(x) + leaf(x+1); saves LR and r4 because it calls BL */
    .global lab_nonleaf
    .type lab_nonleaf, %function
    .thumb_func
lab_nonleaf:
    push  {r4, r5, lr}              @ r4/r5 are callee-saved (AAPCS); LR overwritten by BL
    mov   r4, r0
    bl    lab_leaf
    mov   r5, r0
    adds  r0, r4, #1
    bl    lab_leaf
    add   r0, r0, r5
    pop   {r4, r5, pc}              @ popping into PC returns (interworking via bit 0)
    .size lab_nonleaf, . - lab_nonleaf

/* uint32_t lab_nested(uint32_t x) : three call levels: nested -> nonleaf -> leaf ; returns 2*nonleaf(x) */
    .global lab_nested
    .type lab_nested, %function
    .thumb_func
lab_nested:
    push  {r4, lr}
    bl    lab_nonleaf
    lsls  r0, r0, #1
    pop   {r4, pc}
    .size lab_nested, . - lab_nested

/* uint32_t lab_fact(uint32_t n) : recursive factorial; records the lowest SP reached in lab_min_sp */
    .global lab_fact
    .type lab_fact, %function
    .thumb_func
lab_fact:
    push  {r4, lr}
    ldr   r1, =lab_min_sp
    ldr   r2, [r1]
    mov   r3, sp
    cmp   r3, r2
    it    lo
    strlo r3, [r1]                  @ track the deepest stack pointer
    mov   r4, r0
    cmp   r0, #1
    bls   1f
    subs  r0, r0, #1
    bl    lab_fact
    mul   r0, r0, r4
    pop   {r4, pc}
1:  movs  r0, #1
    pop   {r4, pc}
    .ltorg
    .size lab_fact, . - lab_fact

/* uint32_t lab_stack_used(uint32_t n) : bytes of stack used by lab_fact(n) below the caller's SP */
    .global lab_stack_used
    .type lab_stack_used, %function
    .thumb_func
lab_stack_used:
    push  {r4, lr}
    ldr   r1, =lab_min_sp
    mvn   r2, #0
    str   r2, [r1]                  @ min_sp = 0xFFFFFFFF
    mov   r4, sp                    @ SP before the call
    bl    lab_fact
    ldr   r1, =lab_min_sp
    ldr   r1, [r1]
    sub   r0, r4, r1                @ deepest frame start = min_sp (after PUSH) -> bytes used
    pop   {r4, pc}
    .ltorg
    .size lab_stack_used, . - lab_stack_used

/* uint32_t lab_get_lr(void) / lab_call_get_lr(void) : what does BL put in LR? */
    .global lab_get_lr
    .type lab_get_lr, %function
    .thumb_func
lab_get_lr:
    mov   r0, lr
    bx    lr
    .size lab_get_lr, . - lab_get_lr

    .global lab_call_get_lr
    .type lab_call_get_lr, %function
    .thumb_func
lab_call_get_lr:
    push  {r4, lr}
    bl    lab_get_lr                @ LR = address of the next instruction | 1 (Thumb state)
    .global lab_after_bl
lab_after_bl:
    pop   {r4, pc}
    .size lab_call_get_lr, . - lab_call_get_lr

    .bss
    .align 2
    .global lab_min_sp
lab_min_sp:
    .space 4
