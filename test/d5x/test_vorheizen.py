"""M104/M109 mit T<n>: geheizt wird nur das Werkzeug am Kopf (klippy/extras/d5x_kinematics.py).

Der Slicer schreibt `M104 S240 T2 ; preheat`, waehrend noch ein anderes Werkzeug druckt. Der Kopf hat nur eine Heizung."""

from types import SimpleNamespace

import pytest

from klippy.extras import d5x_kinematics as mod


class Gcmd:
    def __init__(self, **params):
        self.params, self.messages = params, []

    def get_command_parameters(self):
        return self.params

    def get_int(self, name, default=None, minval=None):
        return int(self.params[name]) if name in self.params else default

    def get_float(self, name, default=None):
        return float(self.params.get(name, default))

    def get_commandline(self):
        return str(self.params)

    def respond_info(self, text):
        self.messages.append(text)


def heat(cmd, params, tool=0, docked=0, known=True, dry_run=False):
    """Parameters that reach Klipper's own M104/M109 (None = left out) and the messages."""
    m = mod.D5XKinematicsModule.__new__(mod.D5XKinematicsModule)
    m.active_tool, m.tool_known, m.dry_run = tool, known, dry_run
    m.chamber_heater_name = None
    sv = SimpleNamespace(allVariables={"dx_tool_docked": docked})
    m.printer = SimpleNamespace(
        lookup_object=lambda name, default=None: (
            sv if name == "save_variables" else default
        )
    )
    passed = []
    m.wrapped = {cmd: lambda gcmd: passed.append(gcmd.params)}
    gcmd = Gcmd(**params)
    m._wrapped_heat(cmd, gcmd)
    return (passed[0] if passed else None), gcmd.messages


@pytest.mark.parametrize("cmd", ["M104", "M109"])
@pytest.mark.parametrize("tool,other", [(0, "2"), (2, "0"), (9, "6")])
def test_a_tool_in_its_dock_is_not_heated(cmd, tool, other):
    passed, messages = heat(cmd, {"S": "240", "T": other}, tool=tool)
    assert passed is None
    assert messages == [
        "DTC: T%s ist nicht am Kopf, %s ausgelassen" % (other, cmd)
    ]


def test_switching_off_another_tool_leaves_the_carried_one_hot():
    assert heat("M104", {"S": "0", "T": "0"}, tool=2)[0] is None


@pytest.mark.parametrize("cmd", ["M104", "M109"])
@pytest.mark.parametrize("tool", [0, 1, 2, 3, 6, 7, 8, 9])
def test_the_carried_tool_is_heated_without_t(cmd, tool):
    # with T Klipper would look for [extruder<n>], which does not exist
    passed, messages = heat(cmd, {"S": "240", "T": str(tool)}, tool=tool)
    assert passed == {"S": "240"} and messages == []


@pytest.mark.parametrize("state", [{"docked": 1}, {"known": False}])
def test_empty_or_unknown_head(state):
    assert heat("M104", {"S": "240", "T": "2"}, tool=2, **state)[0] is None


def test_without_t_nothing_changes():
    assert heat("M104", {"S": "215"}, docked=1)[0] == {"S": "215"}
