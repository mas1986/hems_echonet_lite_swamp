"""Switch platform for the HEMS Echonet Lite integration."""

from dataclasses import dataclass
import logging
from typing import Any, override

from pyhems import DeviceClass, EntityDefinition, NodeState

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    DOMAIN,
    EPC_SHARP_AIR_CLEANER_CONTROL,
    MANUFACTURER_SHARP,
)
from .coordinator import EchonetLiteCoordinator
from .entity import (
    EchonetLiteDescribedEntity,
    EchonetLiteEntity,
    EchonetLiteEntityDescription,
    build_platform_descriptions,
    setup_echonet_lite_device_platform,
)
from .prop import BinaryProp
from .runtime import EchonetLiteConfigEntry

_LOGGER = logging.getLogger(__name__)

# shortcut: KIN52's 27-byte 0xF3 only, when another Sharp model is confirmed.
_KIN52_PRODUCT_CODE = "KIN52"
_HUMIDIFICATION_LENGTH = 27
_HUMIDIFICATION_INDEX = 15
_HUMIDIFICATION_ON = 0xFF
_HUMIDIFICATION_OFF = 0x00

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class EchonetLiteSwitchEntityDescription(
    SwitchEntityDescription, EchonetLiteEntityDescription
):
    """Entity description that also stores EPC metadata."""

    prop: BinaryProp

    @classmethod
    @override
    def build_from_entity_def(
        cls,
        class_code: int,
        entity_def: EntityDefinition,
    ) -> EchonetLiteSwitchEntityDescription:
        """Construct a switch description from an EntityDefinition."""
        return cls(
            key=f"{entity_def.epc:02x}",
            prop=BinaryProp.from_entity_def(entity_def),
            **cls._common_kwargs(entity_def),
        )


_DESCRIPTIONS: dict[int, list[EchonetLiteSwitchEntityDescription]] = (
    build_platform_descriptions(Platform.SWITCH, EchonetLiteSwitchEntityDescription)
)


def kin52_humidification_edt(current: bytes, on: bool) -> bytes:
    """Return EPC 0xF3 with the humidification byte set and the rest unchanged."""
    if len(current) != _HUMIDIFICATION_LENGTH:
        raise ValueError(f"expected {_HUMIDIFICATION_LENGTH} bytes, got {len(current)}")
    updated = bytearray(current)
    updated[_HUMIDIFICATION_INDEX] = _HUMIDIFICATION_ON if on else _HUMIDIFICATION_OFF
    return bytes(updated)


def _is_kin52_humidification(node: NodeState) -> bool:
    """Return True when this node is the Sharp KIN52 air cleaner."""
    return (
        node.eoj.class_code == DeviceClass.AIR_CLEANER
        and node.manufacturer_code == MANUFACTURER_SHARP
        and node.product_code == _KIN52_PRODUCT_CODE
        and EPC_SHARP_AIR_CLEANER_CONTROL in node.get_epcs
        and EPC_SHARP_AIR_CLEANER_CONTROL in node.set_epcs
    )


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: EchonetLiteConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up ECHONET Lite switches from a config entry."""

    @callback
    def _entities(coordinator: EchonetLiteCoordinator, node: NodeState) -> list[Entity]:
        entities: list[Entity] = []
        for description in _DESCRIPTIONS.get(node.eoj.class_code, []):
            if not description.should_create(node):
                _LOGGER.debug(
                    "Skipping %s for %s: EPC 0x%02X not meeting criteria",
                    description.key,
                    node.device_key,
                    description.epc,
                )
                continue
            entities.append(EchonetLiteSwitch(coordinator, node, description))
        if _is_kin52_humidification(node):
            entities.append(SharpKin52HumidificationSwitch(coordinator, node))
        return entities

    setup_echonet_lite_device_platform(
        entry,
        async_add_entities,
        platform_domain=Platform.SWITCH.value,
        entity_factory=_entities,
    )


class EchonetLiteSwitch(
    EchonetLiteDescribedEntity[EchonetLiteSwitchEntityDescription], SwitchEntity
):
    """Representation of a writable ECHONET Lite property."""

    @property
    @override
    def is_on(self) -> bool | None:
        """Return the decoded boolean value stored in the coordinator."""
        return self.description.prop.get(self._node)

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Send the On command via the pyhems runtime client."""
        await self._send_prop(self.description.prop, True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Send the Off command via the pyhems runtime client."""
        await self._send_prop(self.description.prop, False)


class SharpKin52HumidificationSwitch(EchonetLiteEntity, SwitchEntity):
    """Humidification switch for the Sharp KIN52 air cleaner.

    EPC 0xF3 is a 27-byte vendor block. Byte 15 is 0xFF when humidification
    is on and 0x00 when it is off. The write sends the whole block.
    """

    _attr_translation_key = "sharp_kin52_humidification"

    def __init__(
        self,
        coordinator: EchonetLiteCoordinator,
        node: NodeState,
    ) -> None:
        """Initialize the switch for one KIN52 node."""
        super().__init__(coordinator, node)
        self._attr_unique_id = f"{node.device_key}-f3-humidification"
        self._subscribed_epcs = frozenset({EPC_SHARP_AIR_CLEANER_CONTROL})

    @property
    @override
    def is_on(self) -> bool | None:
        """Return humidification state from byte 15 of the cached 0xF3 block."""
        data = self._node.properties.get(EPC_SHARP_AIR_CLEANER_CONTROL)
        if data is None or len(data) != _HUMIDIFICATION_LENGTH:
            return None
        byte = data[_HUMIDIFICATION_INDEX]
        if byte == _HUMIDIFICATION_ON:
            return True
        if byte == _HUMIDIFICATION_OFF:
            return False
        return None

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn humidification on."""
        await self._set(True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn humidification off."""
        await self._set(False)

    async def _set(self, on: bool) -> None:
        """Rewrite byte 15, keeping the other cached bytes."""
        if self.is_on is on:
            return
        current = self._node.properties.get(EPC_SHARP_AIR_CLEANER_CONTROL, b"")
        try:
            edt = kin52_humidification_edt(current, on)
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="invalid_property_value",
                translation_placeholders={"error": str(err)},
            ) from err
        await self._send_property(EPC_SHARP_AIR_CLEANER_CONTROL, edt)
