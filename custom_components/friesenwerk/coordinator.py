"""Data coordinator for the FriesenWerk integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import FriesenWerkApi, FriesenWerkAuthError, FriesenWerkError, FriesenWerkNoTariffError
from .const import CONF_VAT, DEFAULT_VAT, DOMAIN, NETWORK_FEE_TIERS, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type FriesenWerkConfigEntry = ConfigEntry[FriesenWerkCoordinator]


@dataclass(frozen=True, slots=True)
class PriceSlot:
    """One quarter hour, net EUR/kWh."""

    start: datetime
    end: datetime
    market: float
    surcharge: float
    network_fee: float
    total: float


@dataclass(frozen=True, slots=True)
class FriesenWerkData:
    """Parsed API response."""

    tariff: dict[str, Any]
    slots: list[PriceSlot]


class FriesenWerkCoordinator(DataUpdateCoordinator[FriesenWerkData]):
    """Polls the API every 15 minutes; sensors pick the current slot locally."""

    config_entry: FriesenWerkConfigEntry

    def __init__(self, hass: HomeAssistant, entry: FriesenWerkConfigEntry, api: FriesenWerkApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api

    @property
    def vat_factor(self) -> float:
        """Factor applied to all net prices, configured by the user like `tax` in evcc."""
        return 1 + float(self.config_entry.options.get(CONF_VAT, DEFAULT_VAT)) / 100

    async def _async_update_data(self) -> FriesenWerkData:
        try:
            raw = await self.api.async_get_prices()
        except FriesenWerkAuthError as err:
            raise ConfigEntryAuthFailed("API-Key ungültig") from err
        except FriesenWerkNoTariffError as err:
            # The tariff has ended: the prices known so far no longer apply.
            if self.data:
                self.data = FriesenWerkData(tariff=self.data.tariff, slots=[])
            raise UpdateFailed("Für diesen Vertrag liegt kein dynamischer Tarif vor") from err
        except FriesenWerkError as err:
            raise UpdateFailed(f"Preis-API nicht erreichbar: {err}") from err

        try:
            slots = [
                PriceSlot(
                    start=datetime.fromisoformat(p["start"]),
                    end=datetime.fromisoformat(p["end"]),
                    market=p["market"],
                    surcharge=p["surcharge"],
                    network_fee=p["network_fee"],
                    total=p["total"],
                )
                for p in raw["prices"]
            ]
            return FriesenWerkData(tariff=raw["tariff"], slots=slots)
        except (KeyError, TypeError, ValueError) as err:
            raise UpdateFailed(f"Unerwartete Antwort der Preis-API: {err!r}") from err

    @property
    def has_current_price(self) -> bool:
        """Whether a price is known for now, even if the last request failed."""
        return self.data is not None and self.slot_at(dt_util.utcnow()) is not None

    @property
    def has_network_fee_tiers(self) -> bool:
        """Whether the network fee varies by time (§ 14a Modul 3) instead of being a fixed component."""
        return any(c["name"] in NETWORK_FEE_TIERS for c in self.data.tariff.get("working_price_components", []))

    def slot_at(self, moment: datetime) -> PriceSlot | None:
        """Return the slot containing the given moment."""
        return next((s for s in self.data.slots if s.start <= moment < s.end), None)

    def slots_on(self, day_offset: int) -> list[PriceSlot]:
        """Return the slots of today (0) or tomorrow (1) in local time."""
        day = dt_util.start_of_local_day().date() + timedelta(days=day_offset)
        return [s for s in self.data.slots if dt_util.as_local(s.start).date() == day]
