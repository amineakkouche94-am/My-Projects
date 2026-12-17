#ifndef LAB2_H
#define LAB2_H
#include <stdint.h>
void lab_loads(uint32_t out[6]);
void lab_endian(uint32_t out[7], uint8_t *scratch);
uint32_t lab_sum_post(const uint32_t *a, uint32_t n);
uint32_t lab_sum_pre(const uint32_t *a, uint32_t n);
uint32_t lab_offset_third(const uint32_t *a);
uint32_t lab_flags_add(uint32_t a, uint32_t b);
uint32_t lab_flags_sub(uint32_t a, uint32_t b);
int32_t lab_max(int32_t a, int32_t b);
uint32_t lab_umax(uint32_t a, uint32_t b);
int32_t lab_abs(int32_t x);
uint32_t lab_clamp_u8(int32_t x);
uint32_t lab_leaf(uint32_t x);
uint32_t lab_nonleaf(uint32_t x);
uint32_t lab_nested(uint32_t x);
uint32_t lab_fact(uint32_t n);
uint32_t lab_stack_used(uint32_t n);
uint32_t lab_call_get_lr(void);
extern const char lab_after_bl[];
#endif
