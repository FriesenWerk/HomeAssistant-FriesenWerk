"""Constants for the FriesenWerk integration."""

from datetime import timedelta

DOMAIN = "friesenwerk"

CONF_URL = "url"
CONF_VAT = "vat"

DEFAULT_URL = "https://preis-api.friesen-werk.de/api/v1"
DEFAULT_VAT = 19.0

UPDATE_INTERVAL = timedelta(minutes=15)

UNIT_PRICE = "EUR/kWh"
UNIT_MONTHLY = "EUR/Monat"

# A tariff with one of these components has time-dependent network fees (§ 14a Modul 3).
NETWORK_FEE_TIERS = {"workingPriceLowLoad", "workingPriceHighLoad"}

COMPONENT_LABELS = {
    "supplierBasePrice": "Grundpreis Versorger",
    "baseFee": "Grundpreis Netzbetreiber",
    "measuringFee": "Messung und Ablesung",
    "paragraph14aModuleOne": "Netzentgeltrabatt § 14a",
    "supplierWorkingPrice": "Arbeitspreis Versorger",
    "supplierPurchasePrice": "Beschaffungskosten",
    "workingPrice": "Arbeitspreis Netzbetreiber",
    "workingPriceLowLoad": "Arbeitspreis Netzbetreiber Niedriglast",
    "workingPriceHighLoad": "Arbeitspreis Netzbetreiber Hochlast",
    "concessionFee": "Konzessionsabgabe",
    "energyFee": "Stromsteuer",
    "eegFee": "EEG-Umlage",
    "ablav": "Umlage abschaltbare Lasten",
    "kwkFee": "Abgabe KWKG",
    "offshoreFee": "Offshore-Haftungsumlage",
    "sku": "§ 19 StromNEV Umlage",
    "priceGuaranteeAdjustment": "Preisgarantie 1. Monat",
}
