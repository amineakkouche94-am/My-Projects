#include "periph_calc.h"

int timer_timebase(uint32_t f_tim, uint32_t f_update, uint32_t arr_max, uint32_t *psc, uint32_t *arr)
{
    if (f_update == 0u || f_update > f_tim) return -1;
    uint64_t total = (uint64_t)f_tim / f_update;              /* (PSC+1)(ARR+1) */
    int exact = ((uint64_t)f_tim % f_update) == 0u;
    for (uint64_t p = 1; p <= 65536u; p++) {                   /* p = PSC + 1, PSC is 16 bits */
        if (exact && total % p != 0u) continue;
        uint64_t a = (total + p / 2u) / p;                     /* ARR + 1, rounded */
        if (a >= 2u && a - 1u <= arr_max) {
            *psc = (uint32_t)(p - 1u);
            *arr = (uint32_t)(a - 1u);
            return (exact && a * p == total) ? 0 : 1;
        }
    }
    if (exact) {                                               /* no exact pair: retry approximately */
        for (uint64_t p = 1; p <= 65536u; p++) {
            uint64_t a = (total + p / 2u) / p;
            if (a >= 2u && a - 1u <= arr_max) { *psc = (uint32_t)(p - 1u); *arr = (uint32_t)(a - 1u); return 1; }
        }
    }
    return -1;
}

uint32_t timer_pwm_ccr(uint32_t arr, uint32_t duty_permille)
{
    if (duty_permille >= 1000u) return arr + 1u;               /* CCR > ARR: output always active */
    return (uint32_t)(((uint64_t)(arr + 1u) * duty_permille + 500u) / 1000u);
}

uint32_t usart_brr(uint32_t f_pclk, uint32_t baud, int over8, int32_t *err_ppm)
{
    /* USARTDIV = f / (8 (2 - OVER8) baud); BRR = mantissa << 4 | fraction (3 bits used when OVER8 = 1) */
    uint32_t div_units = over8 ? 8u : 16u;
    uint64_t scaled = ((uint64_t)f_pclk * 16u + (uint64_t)div_units * baud / 2u) / ((uint64_t)div_units * baud); /* 16*USARTDIV */
    uint32_t mant = (uint32_t)(scaled >> 4), frac = (uint32_t)(scaled & 0xFu);
    if (over8) {                                               /* fraction counts eighths, in bits 2:0 */
        uint64_t s8 = ((uint64_t)f_pclk * 8u + 4u * baud) / (8u * baud);
        mant = (uint32_t)(s8 >> 3); frac = (uint32_t)(s8 & 0x7u);
        scaled = s8 * 2u;
    }
    if (err_ppm) {
        double actual = (double)f_pclk * 16.0 / ((double)div_units * (double)scaled);
        *err_ppm = (int32_t)((actual - baud) * 1e6 / baud + (actual >= baud ? 0.5 : -0.5));
    }
    return (mant << 4) | frac;
}

uint32_t uart_frame_ns(uint32_t baud, uint32_t data_bits, uint32_t parity_bits, uint32_t stop_bits)
{
    uint64_t bits = 1u + data_bits + parity_bits + stop_bits;
    return (uint32_t)((bits * 1000000000ull + baud / 2u) / baud);
}

uint32_t adc_conv_ns(uint32_t f_adcclk, uint32_t sample_cycles, uint32_t resolution_bits)
{
    uint64_t cycles = (uint64_t)sample_cycles + resolution_bits;
    return (uint32_t)((cycles * 1000000000ull + f_adcclk / 2u) / f_adcclk);
}

uint32_t uart_rx_cpu_events(uint32_t n_bytes, int method)
{
    switch (method) {
    case 0: return n_bytes;                                    /* one RXNE poll loop exit per byte */
    case 1: return n_bytes;                                    /* one RXNE interrupt per byte */
    case 2: return n_bytes ? (n_bytes >= 2u ? 2u : 1u) : 0u;   /* half-transfer + transfer-complete */
    default: return 0u;
    }
}
