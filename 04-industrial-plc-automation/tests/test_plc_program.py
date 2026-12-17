"""Consistency between the IEC 61131-3 program, the I/O station map and the HMI client map."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from sim.process import COIL_NAMES, DI_NAMES, IR_NAMES
from tools.rig import ALARM_NAMES, STATUS_FIELDS
from tools.runtime import runtime_available, webserver_dir

ST = (Path(__file__).resolve().parents[1] / "plc" / "tt100.st").read_text()
LOCATED = dict(re.findall(r"^\s*(\w+)\s+AT\s+(%\w+(?:\.\d+)?)\s*:", ST, re.M))


def test_discrete_inputs_and_coils_follow_the_station_order():
    assert [LOCATED[n] for n in DI_NAMES] == [f"%IX100.{i}" for i in range(8)]
    assert [LOCATED[n] for n in COIL_NAMES] == [f"%QX100.{i}" for i in range(6)]
    assert [LOCATED[n] for n in IR_NAMES] == [f"%IW{100 + i}" for i in range(3)]


def test_hmi_status_block_matches_memory_words():
    names = ["HMI_STATE", "HMI_MODE", "HMI_ALARMS", "HMI_UNACK", "HMI_LVL101", "HMI_LVL201", "HMI_OUTPUTS",
             "HMI_INPUTS", "HMI_INTERLOCKS", "HMI_PLC_HB", "HMI_RESULT", "HMI_P101_STARTS", "HMI_P101_RUN_S",
             "HMI_FIRST_OUT", "HMI_SP_ECHO_LOW", "HMI_SP_ECHO_HIGH"]
    assert len(names) == len(STATUS_FIELDS)
    assert [LOCATED[n] for n in names] == [f"%MW{10 + i}" for i in range(16)]
    assert [LOCATED[n] for n in ("HMI_CMD", "HMI_MAN", "HMI_SP_LOW", "HMI_SP_HIGH")] == ["%MW0", "%MW1", "%MW2", "%MW3"]


def test_mbconfig_matches_the_map():
    cfg = (Path(__file__).resolve().parents[1] / "plc" / "mbconfig.cfg").read_text()
    kv = dict(re.findall(r'^(\S+)\s*=\s*"([^"]*)"', cfg, re.M))
    assert kv["device0.Discrete_Inputs_Size"] == str(len(DI_NAMES))
    assert kv["device0.Coils_Size"] == str(len(COIL_NAMES))
    assert kv["device0.Input_Registers_Size"] == str(len(IR_NAMES))
    assert kv["device0.IP_Port"] == "5502" and kv["Polling_Period"] == "100"


def test_trip_mask_covers_alarms_0_to_8():
    assert "trips_mask : WORD := 16#01FF" in ST
    assert len(ALARM_NAMES) == 16


def test_one_task_three_programs_in_order():
    assert "TASK Main(INTERVAL := T#20ms" in ST
    order = re.findall(r"PROGRAM (\w+) WITH Main", ST)
    assert order == ["Supervision", "Sequence", "Outputs"]


@pytest.mark.integration
@pytest.mark.skipif(not runtime_available(), reason="OpenPLC/MatIEC not built")
def test_matiec_translates_the_program(tmp_path):
    ws = webserver_dir()
    shutil.copy(Path(__file__).resolve().parents[1] / "plc" / "tt100.st", tmp_path / "tt100.st")
    r = subprocess.run([str(ws / "iec2c"), "-f", "-l", "-p", "-r", "-R", "-a", "-I", str(ws / "lib"),
                        "-T", str(tmp_path), str(tmp_path / "tt100.st")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "POUS.c").exists() and "PRG_SEQUENCE" in (tmp_path / "POUS.c").read_text().upper()
