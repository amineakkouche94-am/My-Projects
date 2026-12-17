# Cross-build of all firmware images with the Arm GNU toolchain (arm-none-eabi-gcc 13.2).
CROSS   ?= arm-none-eabi-
CC      := $(CROSS)gcc
OBJDUMP := $(CROSS)objdump
SIZE    := $(CROSS)size
B       := ../build/fw
ARCH    := -mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16
INC     := -I../third_party/cmsis_core -I../third_party/cmsis_device_f4 -Icommon -DSTM32F407xx
CFLAGS  := $(ARCH) $(INC) -O1 -g3 -std=c11 -Wall -Wextra -Werror -ffreestanding -ffunction-sections -fdata-sections
ASFLAGS := $(ARCH) $(INC) -g
LDFLAGS := $(ARCH) -nostdlib -nostartfiles -Tcommon/stm32f407vg.ld -Wl,--gc-sections -Wl,--print-memory-usage
LIBS    := -lgcc
STARTUP := common/startup_stm32f407_gnu.S
SYS     := common/system_stm32f407_min.c
SH      := common/semihost.c

IMAGES := sec1_lab1 sec1_lab1_qemu sec2_lab2 sec2_lab2_forcefail sec3_gpio sec3_gpio_test sec567_qemu
all: $(addprefix $(B)/,$(addsuffix .elf,$(IMAGES)))

$(B):
	mkdir -p $(B)

# Section 1: pure assembly, SystemInit not called (original lab), no C library
$(B)/sec1_lab1.elf: $(STARTUP) sec1_project/lab1_main.S | $(B)
	$(CC) $(ASFLAGS) -DPURE_ASM_LAB $^ $(LDFLAGS) -Wl,-Map=$(B)/sec1_lab1.map -o $@ > $(B)/sec1_lab1.memory.txt
	$(OBJDUMP) -d -h $@ > $(B)/sec1_lab1.lst
$(B)/sec1_lab1_qemu.elf: $(STARTUP) sec1_project/lab1_main.S | $(B)
	$(CC) $(ASFLAGS) -DPURE_ASM_LAB -DQEMU_EXIT $^ $(LDFLAGS) -o $@ > /dev/null

# Section 2: assembly exercises + C test runner (semihosting output)
$(B)/sec2_lab2.elf: $(STARTUP) $(SYS) $(SH) sec2_assembly/lab2.S sec2_assembly/main.c | $(B)
	$(CC) $(CFLAGS) -Isec2_assembly $(filter %.c,$^) $(filter %.S,$^) $(LDFLAGS) -Wl,-Map=$(B)/sec2_lab2.map $(LIBS) -o $@ > /dev/null
	$(OBJDUMP) -d $@ > $(B)/sec2_lab2.lst

$(B)/sec2_lab2_forcefail.elf: $(STARTUP) $(SYS) $(SH) sec2_assembly/lab2.S sec2_assembly/main.c | $(B)
	$(CC) $(CFLAGS) -DFORCE_FAIL -Isec2_assembly $(filter %.c,$^) $(filter %.S,$^) $(LDFLAGS) $(LIBS) -o $@ > /dev/null

$(B)/sec3_gpio_test.elf: $(STARTUP) $(SYS) $(SH) sec3_gpio/gpio_led.c sec3_gpio/main.c | $(B)
	$(CC) $(CFLAGS) -DSTEPS=8u -Isec3_gpio $(filter %.c,$^) $(filter %.S,$^) $(LDFLAGS) $(LIBS) -o $@ > /dev/null

# Section 3: register-level GPIO (RCC + GPIOD/GPIOA), CMSIS device header
$(B)/sec3_gpio.elf: $(STARTUP) $(SYS) $(SH) sec3_gpio/gpio_led.c sec3_gpio/main.c | $(B)
	$(CC) $(CFLAGS) -Isec3_gpio $(filter %.c,$^) $(filter %.S,$^) $(LDFLAGS) -Wl,-Map=$(B)/sec3_gpio.map $(LIBS) -o $@ > /dev/null
	$(OBJDUMP) -d $@ > $(B)/sec3_gpio.lst

# Sections 5-7 on the QEMU netduinoplus2 (STM32F405) model: USART2, SysTick, TIM2 + NVIC
$(B)/sec567_qemu.elf: $(STARTUP) $(SYS) $(SH) sec567_qemu/main.c ../host/src/periph_calc.c | $(B)
	$(CC) $(CFLAGS) -I../host/src $(filter %.c,$^) $(filter %.S,$^) $(LDFLAGS) -Wl,-Map=$(B)/sec567_qemu.map $(LIBS) -o $@ > /dev/null
	$(OBJDUMP) -d $@ > $(B)/sec567_qemu.lst

sizes: all
	$(SIZE) -A -x $(B)/sec1_lab1.elf > $(B)/sec1_lab1.size.txt
	$(SIZE) $(addprefix $(B)/,$(addsuffix .elf,$(IMAGES)))

.PHONY: all sizes
