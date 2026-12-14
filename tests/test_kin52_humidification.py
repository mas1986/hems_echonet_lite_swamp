"""KIN52 humidification byte inside Sharp EPC 0xF3."""

from custom_components.echonet_lite.catalog import monitored_epcs_for
from custom_components.echonet_lite.const import (
    EPC_SHARP_AIR_CLEANER_CONTROL,
    MANUFACTURER_SHARP,
)
from custom_components.echonet_lite.switch import kin52_humidification_edt

_OFF = bytes.fromhex(
    "00 00 00 00 10 00 00 00 80 00 00 00 00 ff 00 00"
    " 00 00 00 00 00 00 00 00 00 00 f0"
)


def test_kin52_humidification_changes_only_byte_15() -> None:
    """On sets byte 15 to 0xFF and leaves the other 26 bytes alone."""
    turned_on = kin52_humidification_edt(_OFF, True)

    assert turned_on[15] == 0xFF
    assert turned_on[:15] == _OFF[:15]
    assert turned_on[16:] == _OFF[16:]
    assert kin52_humidification_edt(turned_on, False) == _OFF


def test_kin52_humidification_rejects_a_short_block() -> None:
    """A short 0xF3 must not be padded and written."""
    try:
        kin52_humidification_edt(b"\x00" * 26, True)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_sharp_air_cleaner_monitors_control_block() -> None:
    """0xF3 is monitored for Sharp air cleaners only."""
    sharp = monitored_epcs_for(0x0135, MANUFACTURER_SHARP)
    other = monitored_epcs_for(0x0135, 0x000006)

    assert EPC_SHARP_AIR_CLEANER_CONTROL in sharp
    assert EPC_SHARP_AIR_CLEANER_CONTROL not in other
