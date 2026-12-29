"""Client for the FriesenWerk price API."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp


class FriesenWerkError(Exception):
    """The API could not be reached or answered with an error."""


class FriesenWerkAuthError(FriesenWerkError):
    """The API key is invalid or has been rotated."""


class FriesenWerkNoTariffError(FriesenWerkError):
    """The key is valid, but the contract has no dynamic tariff."""


class FriesenWerkApi:
    """Fetches tariff and quarter-hour prices (net, EUR/kWh)."""

    def __init__(self, session: aiohttp.ClientSession, url: str, api_key: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._api_key = api_key

    async def async_get_prices(self) -> dict[str, Any]:
        """Return tariff and prices for today and tomorrow."""
        try:
            async with asyncio.timeout(30):
                response = await self._session.get(
                    f"{self._url}/prices/home-assistant",
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Accept": "application/json",
                    },
                )
                if response.status == 401:
                    raise FriesenWerkAuthError
                if response.status == 404:
                    raise FriesenWerkNoTariffError("no dynamic tariff for this contract")
                if response.status != 200:
                    raise FriesenWerkError(f"HTTP {response.status}")
                return await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise FriesenWerkError(str(err)) from err
