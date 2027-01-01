"""Konstanten für die Yamaha SR-X40A."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

DOMAIN = "yamaha_srx40a"
PLATFORMS = [
    Platform.MEDIA_PLAYER,
    Platform.SWITCH,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.BINARY_SENSOR,
]

SCAN_INTERVAL = timedelta(seconds=15)
# Nach einem Befehl meldet die Soundbar noch den alten Zustand zurück,
# deshalb wird erst nach kurzer Pause neu gelesen.
REFRESH_DELAY = 2.0
# Beim Einschalten brauchen die Funk-Lautsprecher ein paar Sekunden.
POWER_REFRESH_DELAY = 5.0

# Das Client-Zertifikat wird entweder im Home-Assistant-Konfigurationsordner
# (übersteht Updates) oder direkt im Integrationsordner gesucht.
CERT_FILENAME = "client.pem"
USER_CERT_FILENAME = "yamaha_srx40a_client.pem"


def find_certificate(hass: HomeAssistant) -> str | None:
    """Pfad des Client-Zertifikats finden (blockierend, im Executor aufrufen)."""
    for path in (
        Path(hass.config.path(USER_CERT_FILENAME)),
        Path(__file__).parent / CERT_FILENAME,
    ):
        if path.is_file():
            return str(path)
    return None

# Option: einfache Zusatz-Entities (An/Aus, Lautstärke, Quelle) zusätzlich zum Media Player
CONF_EXTRA_ENTITIES = "extra_entities"

# Optional: Zertifikat bei der Einrichtung laden, falls es nicht selbst abgelegt wurde.
# Es wird nicht mitgeliefert. Die Adressen werden der Reihe nach probiert.
CERT_REPO_URL = "https://github.com/osk2/yamaha-soundbar"
CERT_DOWNLOAD_URLS = (
    "https://raw.githubusercontent.com/osk2/yamaha-soundbar/master/"
    "custom_components/yamaha_soundbar/client.pem",
    "https://raw.githubusercontent.com/jdz99999/yamaha-soundbar/master/"
    "custom_components/yamaha_soundbar/client.pem",
)


def extra_entities_enabled(entry) -> bool:
    """Sollen die einfachen Zusatz-Entities angelegt werden?"""
    return bool(entry.options.get(CONF_EXTRA_ENTITIES, False))
