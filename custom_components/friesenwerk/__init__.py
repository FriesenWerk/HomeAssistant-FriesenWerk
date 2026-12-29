"""The FriesenWerk integration: dynamic tariff prices and price components."""

from __future__ import annotations

from datetime import datetime

from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change

from .api import FriesenWerkApi
from .const import CONF_URL, DEFAULT_URL
from .coordinator import FriesenWerkConfigEntry, FriesenWerkCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: FriesenWerkConfigEntry) -> bool:
    """Set up FriesenWerk from a config entry."""
    api = FriesenWerkApi(
        async_get_clientsession(hass),
        entry.data.get(CONF_URL, DEFAULT_URL),
        entry.data[CONF_API_KEY],
    )
    coordinator = FriesenWerkCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    @callback
    def _quarter_hour(_: datetime) -> None:
        # Prices change every 15 minutes; refresh the states without another API call.
        coordinator.async_update_listeners()

    entry.async_on_unload(
        async_track_time_change(hass, _quarter_hour, minute=[0, 15, 30, 45], second=1)
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FriesenWerkConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: FriesenWerkConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
