"""Minimal client for the SR-X40A (lp.asp over HTTPS with a client certificate).

Based on ha-yamaha-srx40a by @SpaceRichard (MIT License, see LICENSE in this folder):
https://github.com/SpaceRichard/ha-yamaha-srx40a
"""
from __future__ import annotations

import asyncio
import json
import logging
import ssl
from typing import Any
from urllib.parse import quote
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import aiohttp
from yarl import URL

_LOGGER = logging.getLogger(__name__)

SOUND_OBJ = "/qti/iotsys/soundSetting"
ALLPLAY_OBJ = "/qti/iotsys/allplay"

# UPnP (unencrypted) for volume, mute and playback state
UPNP_PORT = 49152
RENDERING = (
    "/upnp/control/rendercontrol1",
    "urn:schemas-upnp-org:service:RenderingControl:1",
)
TRANSPORT = (
    "/upnp/control/rendertransport1",
    "urn:schemas-upnp-org:service:AVTransport:1",
)

# Key in the state -> name in the reply of the soundbar
SPEAKERS = {
    "surround_left": "surroundL",
    "surround_right": "surroundR",
    "subwoofer": "subwoofer",
}

# Option (HA) -> value in the set command
PROGRAM_COMMANDS: dict[str, str] = {
    "standard": "STANDARD",
    "stereo": "STEREO",
    "movie": "MOVIE",
    "game": "GAME",
    "all_mode": "ALL MODE",
}
PROGRAMS = list(PROGRAM_COMMANDS)

# Source (soundPath): option (HA) -> value in the set command
SOURCE_COMMANDS: dict[str, str] = {
    "tv": "TV",
    "hdmi": "HDMI",
    "bluetooth": "Bluetooth",
}
SOURCES = list(SOURCE_COMMANDS)

# Value in the reply (lower case, no spaces or underscores) -> option
_PROGRAM_BY_REPLY = {
    "standard": "standard",
    "stereo": "stereo",
    "movie": "movie",
    "game": "game",
    "allmode": "all_mode",
}


class SrX40aError(Exception):
    """Base error."""


class SrX40aConnectionError(SrX40aError):
    """The soundbar is not reachable."""


class SrX40aResponseError(SrX40aError):
    """Unexpected reply from the soundbar."""


def create_ssl_context(cert_file: str) -> ssl.SSLContext:
    """Build an SSL context with the client certificate (blocking)."""

    def _new() -> ssl.SSLContext:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        # The soundbar uses a self-signed certificate.
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    ctx = _new()
    try:
        ctx.load_cert_chain(cert_file)
    except ssl.SSLError:
        # Old certificate: allow a lower security level and try again.
        ctx = _new()
        ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
        ctx.load_cert_chain(cert_file)
    return ctx


def normalize_program(value: Any) -> str | None:
    """Translate the reported sound program to an option."""
    key = str(value).replace(" ", "").replace("_", "").lower()
    return _PROGRAM_BY_REPLY.get(key)


def normalize_source(value: Any) -> str | None:
    """Translate the reported source to an option."""
    key = str(value).strip().lower()
    return key if key in SOURCE_COMMANDS else None


def parse_metadata(didl: str | None) -> dict[str, str | None]:
    """Read title, artist and album from the DIDL metadata, if present."""
    result: dict[str, str | None] = {
        "media_title": None,
        "media_artist": None,
        "media_album": None,
    }
    if not didl or not didl.lstrip().startswith("<"):
        return result
    try:
        root = ET.fromstring(didl)
    except ET.ParseError:
        return result
    for el in root.iter():
        name = el.tag.split("}")[-1]
        text = (el.text or "").strip()
        if not text:
            continue
        if name == "title" and result["media_title"] is None:
            result["media_title"] = text
        elif name == "artist" and result["media_artist"] is None:
            result["media_artist"] = text
        elif name == "album" and result["media_album"] is None:
            result["media_album"] = text
    return result


def _speaker(info: Any) -> dict[str, Any]:
    """Normalize the information about a wireless speaker."""
    info = info if isinstance(info, dict) else {}
    return {
        "connected": bool(info.get("connected")),
        "paired": bool(info.get("paired")),
        "power": bool(info.get("power_info")),
        "model": info.get("model_name"),
        "firmware": info.get("fw_version"),
        "wifi_signal": info.get("wifi_signal"),
    }


class SrX40aClient:
    """Client for one soundbar."""

    def __init__(self, host: str, ssl_context: ssl.SSLContext) -> None:
        self._host = host
        self._ssl = ssl_context
        self._session: aiohttp.ClientSession | None = None

    def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                # The Yamaha app opens a new connection per command, so do we.
                connector=aiohttp.TCPConnector(ssl=self._ssl, force_close=True),
                timeout=aiohttp.ClientTimeout(total=10),
            )
        return self._session

    async def close(self) -> None:
        """Close the connection."""
        if self._session is not None and not self._session.closed:
            await self._session.close()
        self._session = None

    @staticmethod
    def build_url(host: str, params: dict[str, str]) -> str:
        """Build the URL like the Yamaha app (space as %20, ':' ',' '/' unchanged)."""
        query = "&".join(f"{k}={quote(v, safe=':,/')}" for k, v in params.items())
        return f"https://{host}/lp.asp?{query}"

    @staticmethod
    def build_payload(key: str, value: Any) -> str:
        """Build the payload in the format of the Yamaha app."""
        return "{\n  " + json.dumps(key) + " : " + json.dumps(str(value)) + "\n}"

    async def _request(self, params: dict[str, str]) -> dict[str, Any]:
        url = URL(self.build_url(self._host, params), encoded=True)
        try:
            async with self._get_session().get(url) as resp:
                status = resp.status
                text = await resp.text()
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
            raise SrX40aConnectionError(str(err) or type(err).__name__) from err
        if status != 200:
            raise SrX40aResponseError(f"HTTP {status}")
        try:
            data = json.loads(text)
        except ValueError as err:
            raise SrX40aResponseError("The reply is not JSON") from err
        if not isinstance(data, dict):
            raise SrX40aResponseError("The reply is not a JSON object")
        return data

    async def _adk(self, obj: str, method: str, payload: str = "{}") -> dict[str, Any]:
        return await self._request(
            {
                "dst": "linkplay.adk",
                "iface": "linkplay.adk",
                "obj": obj,
                "method": method,
                "payload": payload,
            }
        )

    async def _set(self, obj: str, method: str, key: str, value: Any) -> None:
        data = await self._adk(obj, method, self.build_payload(key, value))
        if data.get("status") != "ok":
            raise SrX40aResponseError(f"{method} was not confirmed")

    async def get_info(self) -> dict[str, Any]:
        """Read the device information (name, UUID, firmware)."""
        return await self._request(
            {
                "dst": "linkplay.system",
                "iface": "linkplay.system",
                "method": "getInfo",
                "payload": '{"name":"none"}',
            }
        )

    async def get_state(self) -> dict[str, Any]:
        """Read and normalize all settings."""
        sound = (await self._adk(SOUND_OBJ, "getSoundSetting")).get("soundSetting")
        allplay = (await self._adk(ALLPLAY_OBJ, "getAllplaySetting")).get(
            "allplaySetting"
        )
        if not isinstance(sound, dict) or not isinstance(allplay, dict):
            raise SrX40aResponseError("Unexpected reply")
        try:
            surround = allplay["surroundInfo"]
            state: dict[str, Any] = {
                # "powerSaving" is the power switch on this soundbar: true = on
                "power": bool(sound["powerSaving"]),
                "source": normalize_source(sound["soundPath"]),
                "sound_program": normalize_program(sound["soundProgram"]),
                "clear_voice": bool(sound["clearVoice"]),
                "bass_extension": bool(sound["bassExtension"]),
                "subwoofer_volume": int(allplay["subwooferVolume"]),
                "surround_left_volume": int(surround["surroundL"]["volume"]),
                "surround_right_volume": int(surround["surroundR"]["volume"]),
                "speakers": {
                    key: _speaker(surround.get(name))
                    for key, name in SPEAKERS.items()
                },
            }
        except (KeyError, TypeError, ValueError) as err:
            raise SrX40aResponseError(f"Unexpected reply: {err!r}") from err
        state.update(await self.get_playback())
        return state

    async def get_playback(self) -> dict[str, Any]:
        """Read volume, mute and playback over UPnP. Errors here keep the rest intact."""
        playback: dict[str, Any] = {
            "volume": None,
            "muted": None,
            "transport_state": None,
            "media_title": None,
            "media_artist": None,
            "media_album": None,
        }
        try:
            volume = await self._soap(
                RENDERING, "GetVolume", {"InstanceID": "0", "Channel": "Master"}
            )
            mute = await self._soap(
                RENDERING, "GetMute", {"InstanceID": "0", "Channel": "Master"}
            )
            playback["volume"] = int(volume["CurrentVolume"])
            playback["muted"] = mute["CurrentMute"].strip().lower() in ("1", "true")
        except (SrX40aError, KeyError, ValueError) as err:
            _LOGGER.debug("Could not read the volume: %r", err)
        try:
            info = await self._soap(TRANSPORT, "GetTransportInfo", {"InstanceID": "0"})
            playback["transport_state"] = info.get("CurrentTransportState")
            position = await self._soap(
                TRANSPORT, "GetPositionInfo", {"InstanceID": "0"}
            )
            playback.update(parse_metadata(position.get("TrackMetaData")))
        except SrX40aError as err:
            _LOGGER.debug("Could not read the playback state: %r", err)
        return playback

    async def _soap(
        self, service: tuple[str, str], action: str, args: dict[str, str]
    ) -> dict[str, str]:
        """Call a UPnP action and return its output values."""
        control, service_type = service
        arguments = "".join(f"<{k}>{escape(v)}</{k}>" for k, v in args.items())
        body = (
            '<?xml version="1.0"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
            f'<u:{action} xmlns:u="{service_type}">{arguments}</u:{action}>'
            "</s:Body></s:Envelope>"
        )
        headers = {
            "Content-Type": 'text/xml; charset="utf-8"',
            "SOAPACTION": f'"{service_type}#{action}"',
        }
        url = f"http://{self._host}:{UPNP_PORT}{control}"
        try:
            async with self._get_session().post(
                url, data=body.encode(), headers=headers
            ) as resp:
                status = resp.status
                text = await resp.text()
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
            raise SrX40aConnectionError(str(err) or type(err).__name__) from err
        if status != 200:
            raise SrX40aResponseError(f"UPnP {action}: HTTP {status}")
        try:
            root = ET.fromstring(text)
        except ET.ParseError as err:
            raise SrX40aResponseError(f"UPnP {action}: invalid XML") from err
        for el in root.iter():
            if el.tag.split("}")[-1] == f"{action}Response":
                return {c.tag.split("}")[-1]: (c.text or "") for c in el}
        raise SrX40aResponseError(f"UPnP {action}: no response in the XML")

    async def set_volume(self, level: int) -> None:
        """Set the main volume, 0 to 100."""
        await self._soap(
            RENDERING,
            "SetVolume",
            {"InstanceID": "0", "Channel": "Master", "DesiredVolume": str(level)},
        )

    async def set_mute(self, muted: bool) -> None:
        await self._soap(
            RENDERING,
            "SetMute",
            {"InstanceID": "0", "Channel": "Master", "DesiredMute": str(int(muted))},
        )

    async def set_power(self, on: bool) -> None:
        await self._set(SOUND_OBJ, "setPowerSaving", "powerSaving", int(on))

    async def set_source(self, option: str) -> None:
        await self._set(SOUND_OBJ, "setSoundPath", "soundPath", SOURCE_COMMANDS[option])

    async def set_sound_program(self, option: str) -> None:
        await self._set(
            SOUND_OBJ, "setSoundProgram", "soundProgram", PROGRAM_COMMANDS[option]
        )

    async def set_clear_voice(self, on: bool) -> None:
        await self._set(SOUND_OBJ, "setClearVoice", "clearVoice", int(on))

    async def set_bass_extension(self, on: bool) -> None:
        await self._set(SOUND_OBJ, "setBassExtension", "bassExtension", int(on))

    async def set_subwoofer_volume(self, value: int) -> None:
        await self._set(ALLPLAY_OBJ, "setSubwooferVolume", "subwooferVolume", value)

    async def set_surround_left_volume(self, value: int) -> None:
        await self._set(ALLPLAY_OBJ, "setSurroundLVolume", "surroundLVolume", value)

    async def set_surround_right_volume(self, value: int) -> None:
        await self._set(ALLPLAY_OBJ, "setSurroundRVolume", "surroundRVolume", value)
