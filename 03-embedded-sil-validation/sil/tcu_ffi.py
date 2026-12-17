"""ctypes binding of the vendored controller core (tcu_core 1.0.0).

The structures mirror ``vendor/tcu_core/include/tcu.h`` field by field. ``Core.check_layout()``
compares every size and offset with the values compiled into the library by ``shim/sil_layout.c``;
``Core()`` runs that check and the API version check before anything else, so a header change that
was not mirrored here stops the harness instead of corrupting memory.
"""
from __future__ import annotations

import ctypes as C
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LIB = ROOT / "build" / "libtcu_sil.so"
SUPPORTED_MAJOR = 1

# ---- enums and flags (tcu.h) --------------------------------------------------------------------
STATE_INIT, STATE_IDLE, STATE_RUN, STATE_WARNING, STATE_FAULT = range(5)
STATE_NAMES = ("INIT", "IDLE", "RUN", "WARN", "FAULT")

CMD_NONE, CMD_START, CMD_STOP, CMD_RESET, CMD_SETPOINT, CMD_STATUS = range(6)
CMD_NAMES = {"START": CMD_START, "STOP": CMD_STOP, "RESET": CMD_RESET, "SP": CMD_SETPOINT, "STATUS": CMD_STATUS}

RES_NONE, RES_OK, RES_REJ_STATE, RES_REJ_RANGE, RES_REJ_ACTIVE = range(5)
RESULT_NAMES = ("NONE", "OK", "REJ_STATE", "REJ_RANGE", "REJ_ACTIVE")

FAULT_SENSOR_LOW = 1 << 0
FAULT_SENSOR_HIGH = 1 << 1
FAULT_STALE = 1 << 2
FAULT_OVERTEMP = 1 << 3
FAULT_RATE = 1 << 4
FAULT_NO_RESPONSE = 1 << 5
FAULT_NAMES = {FAULT_SENSOR_LOW: "SENSOR_LOW", FAULT_SENSOR_HIGH: "SENSOR_HIGH", FAULT_STALE: "STALE",
               FAULT_OVERTEMP: "OVERTEMP", FAULT_RATE: "RATE", FAULT_NO_RESPONSE: "NO_RESPONSE"}

EVT_STATE_CHANGED = 1 << 0
EVT_FAULT_LATCHED = 1 << 1
EVT_COMMAND = 1 << 2


def fault_names(bits: int) -> list[str]:
    return [name for bit, name in FAULT_NAMES.items() if bits & bit]


# ---- structures ---------------------------------------------------------------------------------
class TcuCommand(C.Structure):
    _fields_ = [("type", C.c_int), ("value", C.c_float)]


class TcuConfig(C.Structure):
    _fields_ = [
        ("adc_vref_v", C.c_float), ("adc_full_scale", C.c_uint16), ("sensor_offset_v", C.c_float),
        ("sensor_slope_v_per_c", C.c_float), ("raw_min", C.c_uint16), ("raw_max", C.c_uint16),
        ("range_debounce", C.c_uint8), ("stale_limit", C.c_uint8), ("init_samples", C.c_uint8),
        ("filter_alpha", C.c_float), ("control_period_s", C.c_float), ("kp", C.c_float), ("ki", C.c_float),
        ("setpoint_default_c", C.c_float), ("setpoint_min_c", C.c_float), ("setpoint_max_c", C.c_float),
        ("warn_on_c", C.c_float), ("warn_off_c", C.c_float), ("warn_duty_limit", C.c_float), ("trip_c", C.c_float),
        ("trip_reset_c", C.c_float), ("rate_limit_c", C.c_float), ("noresp_samples", C.c_uint16),
        ("noresp_min_rise_c", C.c_float),
    ]


class TcuInputs(C.Structure):
    _fields_ = [("adc_raw", C.c_uint16), ("sample_fresh", C.c_bool), ("cmd", TcuCommand)]


class TcuOutputs(C.Structure):
    _fields_ = [
        ("duty", C.c_float), ("state", C.c_int), ("prev_state", C.c_int), ("faults_latched", C.c_uint32),
        ("faults_active", C.c_uint32), ("faults_new", C.c_uint32), ("temp_raw_c", C.c_float),
        ("temp_filt_c", C.c_float), ("setpoint_c", C.c_float), ("cmd_type", C.c_int), ("cmd_result", C.c_int),
        ("events", C.c_uint32),
    ]


class TcuPi(C.Structure):
    _fields_ = [("integ", C.c_float)]


class TcuMonitor(C.Structure):
    _fields_ = [
        ("temp_raw_c", C.c_float), ("temp_filt_c", C.c_float), ("temp_prev_c", C.c_float), ("have_prev", C.c_bool),
        ("primed", C.c_bool), ("valid_count", C.c_uint8), ("low_count", C.c_uint8), ("high_count", C.c_uint8),
        ("stale_count", C.c_uint8), ("overtemp", C.c_bool), ("noresp_count", C.c_uint16),
        ("noresp_start_c", C.c_float),
    ]


class Tcu(C.Structure):
    _fields_ = [
        ("cfg", TcuConfig), ("state", C.c_int), ("setpoint_c", C.c_float), ("duty", C.c_float),
        ("saturated_high", C.c_bool), ("faults_latched", C.c_uint32), ("pi", TcuPi), ("mon", TcuMonitor),
    ]


STRUCTS = {"tcu_command_t": TcuCommand, "tcu_config_t": TcuConfig, "tcu_inputs_t": TcuInputs,
           "tcu_outputs_t": TcuOutputs, "tcu_pi_t": TcuPi, "tcu_monitor_t": TcuMonitor, "tcu_t": Tcu}
SCALARS = {"tcu_state_t": C.c_int, "tcu_cmd_type_t": C.c_int, "tcu_cmd_result_t": C.c_int, "bool": C.c_bool}


class LayoutError(RuntimeError):
    pass


class VersionError(RuntimeError):
    pass


@dataclass(frozen=True)
class StepResult:
    """Python copy of one tcu_outputs_t (decoupled from the ctypes buffer)."""
    duty: float
    state: int
    prev_state: int
    faults_latched: int
    faults_active: int
    faults_new: int
    temp_raw_c: float
    temp_filt_c: float
    setpoint_c: float
    cmd_type: int
    cmd_result: int
    events: int


def _load(path: Path) -> C.CDLL:
    lib = C.CDLL(str(path))
    lib.tcu_api_version.restype = C.c_char_p
    lib.tcu_config_default.argtypes = [C.POINTER(TcuConfig)]
    lib.tcu_config_validate.argtypes = [C.POINTER(TcuConfig)]
    lib.tcu_config_validate.restype = C.c_uint32
    lib.tcu_init.argtypes = [C.POINTER(Tcu), C.POINTER(TcuConfig)]
    lib.tcu_step.argtypes = [C.POINTER(Tcu), C.POINTER(TcuInputs), C.POINTER(TcuOutputs)]
    lib.tcu_adc_to_celsius.argtypes = [C.POINTER(TcuConfig), C.c_uint16]
    lib.tcu_adc_to_celsius.restype = C.c_float
    lib.tcu_state_name.argtypes = [C.c_int]
    lib.tcu_state_name.restype = C.c_char_p
    lib.sil_layout_count.restype = C.c_size_t
    lib.sil_layout_name.argtypes = [C.c_size_t]
    lib.sil_layout_name.restype = C.c_char_p
    lib.sil_layout_value.argtypes = [C.c_size_t]
    lib.sil_layout_value.restype = C.c_size_t
    return lib


def library_path() -> Path:
    return Path(os.environ.get("TCU_SIL_LIB", DEFAULT_LIB))


_LIB: C.CDLL | None = None


def lib() -> C.CDLL:
    """Load the library once, check API version and structure layout."""
    global _LIB
    if _LIB is None:
        path = library_path()
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run `make lib` first")
        candidate = _load(path)
        check_version(candidate)
        check_layout(candidate)
        _LIB = candidate
    return _LIB


def api_version(lib_: C.CDLL) -> str:
    return lib_.tcu_api_version().decode()


def check_version(lib_: C.CDLL) -> str:
    version = api_version(lib_)
    major = int(version.split(".")[0])
    if major != SUPPORTED_MAJOR:
        raise VersionError(f"tcu_core {version}: harness supports major version {SUPPORTED_MAJOR}")
    return version


def compiled_layout(lib_: C.CDLL) -> dict[str, int]:
    return {lib_.sil_layout_name(i).decode(): int(lib_.sil_layout_value(i)) for i in range(lib_.sil_layout_count())}


def python_layout() -> dict[str, int]:
    out: dict[str, int] = {}
    for cname, struct in STRUCTS.items():
        out[cname] = C.sizeof(struct)
        for field, _ in struct._fields_:
            out[f"{cname}.{field}"] = getattr(struct, field).offset
    for cname, scalar in SCALARS.items():
        out[cname] = C.sizeof(scalar)
    return out


def check_layout(lib_: C.CDLL) -> int:
    """Raise LayoutError unless every compiled size/offset equals the ctypes one; return the number checked."""
    compiled, mirrored = compiled_layout(lib_), python_layout()
    missing = sorted(set(mirrored) - set(compiled))
    unexpected = sorted(set(compiled) - set(mirrored))
    wrong = sorted(k for k in compiled.keys() & mirrored.keys() if compiled[k] != mirrored[k])
    if missing or unexpected or wrong:
        raise LayoutError(f"layout mismatch: missing={missing} unexpected={unexpected} "
                          f"wrong={[(k, compiled[k], mirrored[k]) for k in wrong]}")
    return len(compiled)


def default_config() -> TcuConfig:
    cfg = TcuConfig()
    lib().tcu_config_default(C.byref(cfg))
    return cfg


def validate(cfg: TcuConfig) -> int:
    return int(lib().tcu_config_validate(C.byref(cfg)))


class Core:
    """One controller instance: owns its tcu_t and the input/output buffers."""

    def __init__(self, cfg: TcuConfig | None = None):
        self._lib = lib()
        self.cfg = cfg if cfg is not None else default_config()
        err = validate(self.cfg)
        if err:
            raise ValueError(f"invalid tcu_config_t (error bits 0x{err:02X})")
        self._t = Tcu()
        self._in = TcuInputs()
        self._out = TcuOutputs()
        self._lib.tcu_init(C.byref(self._t), C.byref(self.cfg))

    def step(self, adc_raw: int, fresh: bool, cmd: int = CMD_NONE, value: float = 0.0) -> StepResult:
        self._in.adc_raw = int(adc_raw)
        self._in.sample_fresh = bool(fresh)
        self._in.cmd.type = int(cmd)
        self._in.cmd.value = float(value)
        self._lib.tcu_step(C.byref(self._t), C.byref(self._in), C.byref(self._out))
        o = self._out
        return StepResult(o.duty, o.state, o.prev_state, o.faults_latched, o.faults_active, o.faults_new,
                          o.temp_raw_c, o.temp_filt_c, o.setpoint_c, o.cmd_type, o.cmd_result, o.events)

    @property
    def integral(self) -> float:
        return float(self._t.pi.integ)

    def adc_to_celsius(self, raw: int) -> float:
        return float(self._lib.tcu_adc_to_celsius(C.byref(self.cfg), int(raw)))
