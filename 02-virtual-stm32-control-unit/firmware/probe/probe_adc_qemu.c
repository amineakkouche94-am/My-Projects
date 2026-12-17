/* probe_adc_qemu.c -- evidence for the virtual-sensor decision: start eight ADC1 conversions on the
 * QEMU netduinoplus2 machine and print the results through semihosting. QEMU has no way to feed an
 * analogue voltage into this model, so whatever it returns cannot represent a sensor. */
#include "semihost.h"
#include "stm32f4xx.h"
#include "tcu_protocol.h"

int main(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_ADC1EN;
    ADC1->CR1 = 0u;
    ADC1->SQR3 = 1u;
    ADC1->CR2 = ADC_CR2_ADON;
    for (unsigned i = 0u; i < 8u; i++) {
        ADC1->CR2 |= ADC_CR2_SWSTART;
        uint32_t polls = 0u;
        while ((ADC1->SR & ADC_SR_EOC) == 0u && polls < 100000u) {
            polls++;
        }
        char num[12];
        (void)tcu_format_u32(num, sizeof num, ADC1->DR & 0xFFFu);
        sh_puts("ADC1 conversion ");
        sh_puts(num);
        sh_puts(polls >= 100000u ? " (EOC timeout)\n" : "\n");
    }
    sh_exit(0);
}
