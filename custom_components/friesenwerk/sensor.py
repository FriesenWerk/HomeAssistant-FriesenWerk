"""Sensors for the FriesenWerk integration. All values are net prices times the configured VAT factor."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import COMPONENT_LABELS, DOMAIN, UNIT_MONTHLY, UNIT_PRICE
from .coordinator import FriesenWerkConfigEntry, FriesenWerkCoordinator, PriceSlot


def _now(c: FriesenWerkCoordinator) -> PriceSlot | None:
    return c.slot_at(dt_util.utcnow())


def _next(c: FriesenWerkCoordinator) -> PriceSlot | None:
    return c.slot_at(dt_util.utcnow() + timedelta(minutes=15))


def _today(c: FriesenWerkCoordinator) -> list[float]:
    return [s.total for s in c.slots_on(0)]


@dataclass(frozen=True, kw_only=True)
class FriesenWerkSensorDescription(SensorEntityDescription):
    """Net value in EUR/kWh, VAT is applied by the entity."""

    value_fn: Callable[[FriesenWerkCoordinator], float | None]


PRICE_SENSORS = (
    FriesenWerkSensorDescription(
        key="current_price",
        translation_key="current_price",
        value_fn=lambda c: (s := _now(c)) and s.total,
    ),
    FriesenWerkSensorDescription(
        key="next_price",
        translation_key="next_price",
        value_fn=lambda c: (s := _next(c)) and s.total,
    ),
    FriesenWerkSensorDescription(
        key="market_price",
        translation_key="market_price",
        value_fn=lambda c: (s := _now(c)) and s.market,
    ),
    FriesenWerkSensorDescription(
        key="surcharge",
        translation_key="surcharge",
        value_fn=lambda c: (s := _now(c)) and s.surcharge,
    ),
    FriesenWerkSensorDescription(
        key="today_min",
        translation_key="today_min",
        value_fn=lambda c: min(_today(c), default=None),
    ),
    FriesenWerkSensorDescription(
        key="today_max",
        translation_key="today_max",
        value_fn=lambda c: max(_today(c), default=None),
    ),
    FriesenWerkSensorDescription(
        key="today_average",
        translation_key="today_average",
        value_fn=lambda c: sum(p) / len(p) if (p := _today(c)) else None,
    ),
)

# Only for tariffs with § 14a Modul 3; otherwise the network fee is a regular price component.
NETWORK_FEE_SENSOR = FriesenWerkSensorDescription(
    key="network_fee",
    translation_key="network_fee",
    value_fn=lambda c: s.network_fee if c.has_network_fee_tiers and (s := _now(c)) else None,
)


COMPONENT_GROUPS = (
    ("working_price_components", UNIT_PRICE),
    ("base_price_components_eur_month", UNIT_MONTHLY),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FriesenWerkConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the price sensors plus one sensor per price component of the tariff."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(FriesenWerkPriceSensor(coordinator, d) for d in PRICE_SENSORS),
            FriesenWerkComponentSensor(coordinator, "base_price_eur_month", None, UNIT_MONTHLY),
        ]
    )

    if not coordinator.has_network_fee_tiers:
        registry = er.async_get(hass)
        if entity_id := registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, f"{entry.unique_id}_{NETWORK_FEE_SENSOR.key}"
        ):
            registry.async_remove(entity_id)

    known: set[tuple[str, str]] = set()
    network_fee_added = False

    @callback
    def _add_new_components() -> None:
        """Add sensors for components that are new in the tariff, e.g. after a switch to Modul 3."""
        nonlocal network_fee_added
        if coordinator.has_network_fee_tiers and not network_fee_added:
            network_fee_added = True
            async_add_entities([FriesenWerkPriceSensor(coordinator, NETWORK_FEE_SENSOR)])
        new = [
            (group, component["name"], unit)
            for group, unit in COMPONENT_GROUPS
            for component in coordinator.data.tariff.get(group, [])
            if (group, component["name"]) not in known
        ]
        known.update((group, name) for group, name, _ in new)
        if new:
            async_add_entities(FriesenWerkComponentSensor(coordinator, *args) for args in new)

    _add_new_components()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_components))


class FriesenWerkEntity(CoordinatorEntity[FriesenWerkCoordinator], SensorEntity):
    """Common device for all sensors of one contract."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FriesenWerkCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            name=entry.title,
            manufacturer="FriesenWerk",
            model=coordinator.data.tariff.get("name"),
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.friesen-werk.de",
        )

    @property
    def available(self) -> bool:
        """Prices are known up to two days ahead, so a failed request does not matter until they run out."""
        return super().available or self.coordinator.has_current_price


class FriesenWerkPriceSensor(FriesenWerkEntity):
    """Quarter-hour based price in EUR/kWh."""

    entity_description: FriesenWerkSensorDescription
    _attr_native_unit_of_measurement = UNIT_PRICE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 4
    _unrecorded_attributes = frozenset({"prices_today", "prices_tomorrow", "raw_today", "raw_tomorrow"})

    def __init__(self, coordinator: FriesenWerkCoordinator, description: FriesenWerkSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        value = self.entity_description.value_fn(self.coordinator)
        return None if value is None else round(value * self.coordinator.vat_factor, 6)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key != "current_price":
            return None
        factor = self.coordinator.vat_factor
        attributes: dict[str, Any] = {}
        for day, offset in (("today", 0), ("tomorrow", 1)):
            slots = [
                (s.start.isoformat(), s.end.isoformat(), round(s.total * factor, 6))
                for s in self.coordinator.slots_on(offset)
            ]
            attributes[f"prices_{day}"] = [{"start": start, "end": end, "price": price} for start, end, price in slots]
            # Same prices in the format Predbat reads (metric_spot_import).
            attributes[f"raw_{day}"] = [{"start": start, "end": end, "value": price} for start, end, price in slots]
        return attributes


class FriesenWerkComponentSensor(FriesenWerkEntity):
    """A price component of the tariff, or the summed base price."""

    def __init__(self, coordinator: FriesenWerkCoordinator, group: str, name: str | None, unit: str) -> None:
        super().__init__(coordinator, f"{group}_{name}" if name else group)
        self._group = group
        self._component = name
        self._attr_native_unit_of_measurement = unit
        self._attr_suggested_display_precision = 4 if unit == UNIT_PRICE else 2
        if name:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_name = COMPONENT_LABELS.get(name, name)
        else:
            self._attr_translation_key = "base_price"

    @property
    def native_value(self) -> float | None:
        tariff = self.coordinator.data.tariff
        if self._component is None:
            value = tariff.get(self._group)
        else:
            value = next(
                (c["amount"] for c in tariff.get(self._group, []) if c["name"] == self._component),
                None,
            )
        return None if value is None else round(value * self.coordinator.vat_factor, 6)
