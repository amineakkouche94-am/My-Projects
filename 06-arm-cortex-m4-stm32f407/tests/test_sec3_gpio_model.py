"""Section 3: register-level GPIO code executed on Unicorn against a Python model of RCC/GPIOA/GPIOD.

The register model is written for this repository. It checks the register programming sequence the firmware
performs: clock enable first, MODER, BSRR and IDR."""
import pytest
from unicorn import UC_MEM_WRITE  # noqa: F401  (documentation of the hook type)

from cortexm import CortexM
from elfutil import FW

RCC_AHB1ENR = 0x40023830
GPIOA, GPIOD = 0x40020000, 0x40020C00
MODER, OTYPER, OSPEEDR, PUPDR, IDR, ODR, BSRR = 0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18


class GpioModel:
    """Register file with the RM0090 behaviours that matter here:
    - a GPIO port ignores writes while its AHB1ENR clock bit is 0 (reads return 0),
    - BSRR is write-only: bits 0..15 set ODR bits, bits 16..31 reset them (set wins),
    - IDR of PA0 reflects the simulated user button."""

    def __init__(self, button_schedule):
        self.regs = {}
        self.log = []                 # (register name, value) for every write
        self.odr_history = []
        self.button_schedule = button_schedule
        self.idr_reads = 0

    def _name(self, addr):
        for base, port, bit in ((GPIOA, "GPIOA", 0), (GPIOD, "GPIOD", 3)):
            if base <= addr < base + 0x400:
                return port, bit, addr - base
        return None, None, None

    def on_write(self, uc, access, addr, size, value, user):
        if addr == RCC_AHB1ENR:
            self.regs[addr] = value
            self.log.append(("RCC_AHB1ENR", value))
            return
        port, bit, off = self._name(addr)
        if port is None:
            return
        if not (self.regs.get(RCC_AHB1ENR, 0) >> bit) & 1:
            self.log.append((f"{port}+{off:#x} IGNORED (clock off)", value))
            return
        if off == BSRR:
            odr = self.regs.get(addr - BSRR + ODR, 0)
            odr = (odr & ~(value >> 16)) | (value & 0xFFFF)
            self.regs[addr - BSRR + ODR] = odr & 0xFFFF
            if port == "GPIOD":
                self.odr_history.append(odr & 0xF000)
        else:
            self.regs[addr] = value
        self.log.append((f"{port}+{off:#x}", value))
        # keep Unicorn's backing memory consistent for subsequent read-modify-write cycles
        uc.mem_write(addr, (self.regs.get(addr, 0) if off != BSRR else 0).to_bytes(4, "little"))

    def on_read(self, uc, access, addr, size, value, user):
        if addr == GPIOA + IDR:
            pressed = self.button_schedule(self.idr_reads)
            self.idr_reads += 1
            uc.mem_write(addr, (1 if pressed else 0).to_bytes(4, "little"))


@pytest.fixture
def run(tmp_path):
    def _run(schedule):
        model = GpioModel(schedule)
        cpu = CortexM(FW / "sec3_gpio_test.elf", tmp_path, periph_model=model)
        cpu.call("gpio_init")
        idx = 0
        for i in range(8):
            idx = cpu.call("led_step", idx, 1 if schedule(i) else 0)
        return model, cpu
    return _run


def test_clock_enabled_before_configuration(run):
    model, _ = run(lambda i: False)
    names = [n for n, _ in model.log]
    assert names[0] == "RCC_AHB1ENR"
    assert model.log[0][1] & 0b1001 == 0b1001                      # GPIOAEN (bit 0) and GPIODEN (bit 3)
    assert not any("IGNORED" in n for n in names)


def test_pd12_15_outputs_push_pull(run):
    model, _ = run(lambda i: False)
    moder = model.regs[GPIOD + MODER]
    assert (moder >> 24) & 0xFF == 0b01010101                       # PD12..15 = general-purpose output
    assert model.regs.get(GPIOD + OTYPER, 0) & 0xF000 == 0          # push-pull
    assert model.regs.get(GPIOA + MODER, 0) & 0b11 == 0             # PA0 input


def test_rotation_sequence(run):
    model, _ = run(lambda i: False)
    # first BSRR write in gpio_init turns all LEDs off, then one LED rotates PD12 -> PD15
    assert model.odr_history[0] == 0
    assert model.odr_history[1:] == [0x1000, 0x2000, 0x4000, 0x8000] * 2


def test_button_lights_all_leds(run):
    model, _ = run(lambda i: i in (2, 3))
    assert model.odr_history[1:] == [0x1000, 0x2000, 0xF000, 0xF000, 0x4000, 0x8000, 0x1000, 0x2000]


def test_model_detects_missing_clock_enable(tmp_path):
    """Test of the test: if RCC is not written first, the model reports ignored writes."""
    model = GpioModel(lambda i: False)
    cpu = CortexM(FW / "sec3_gpio_test.elf", tmp_path, periph_model=model)
    cpu.call("led_step", 0, 0)                                     # skip gpio_init on purpose
    assert any("IGNORED" in n for n, _ in model.log)


def test_full_main_loop_runs(tmp_path):
    """Run Reset_Handler -> SystemInit -> main for STEPS = 8 and check the final flag."""
    model = GpioModel(lambda i: False)
    cpu = CortexM(FW / "sec3_gpio_test.elf", tmp_path, periph_model=model)
    from unicorn import arm_const as A
    cpu.uc.mem_map(0xE0000000, 0x100000)                           # System Control Space (CPACR, VTOR)
    cpu.uc.reg_write(A.UC_ARM_REG_SP, cpu.sp_top)
    done = cpu.syms["demo_done"]
    try:
        cpu.uc.emu_start(cpu.syms["Reset_Handler"] | 1, 0, count=200_000)
    except Exception:
        pass
    assert cpu.read_u32(done)[0] == 1
    assert len(model.odr_history) == 9
