[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)

# Yamaha Soundbar

Control Yamaha soundbars that use a Linkplay A118 or A128 module from Home Assistant, over your local network.

## Supported models

| Model | Status |
| --- | --- |
| YAS-109, YAS-209 | Tested |
| ATS-1090, ATS-2090 | Used by contributors and users |
| SR-X40A | Tested |
| SR-X50A, ATS-X500 | Untested: appear to use the same API as the SR-X40A (feedback welcome) |
| MusicCast models such as the YAS-706 | Not supported: use the built-in [Yamaha MusicCast integration](https://www.home-assistant.io/integrations/yamaha_musiccast/) |

## Installation

Yamaha Soundbar is in the [HACS](https://hacs.xyz) default store, so you don't need to add a custom repository. Home Assistant 2024.11.0 or newer is required.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=osk2&repository=yamaha-soundbar&category=integration)

1. In HACS, search for **Yamaha Soundbar** and download it, or use the button above. To install without HACS, copy `custom_components/yamaha_soundbar` to `<config directory>/custom_components/yamaha_soundbar`.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services**. If your soundbar was discovered, confirm it. Otherwise select **Add integration > Yamaha Soundbar** and enter its host name or IP address.

A fixed IP address (DHCP reservation) for the soundbar is recommended.

### Upgrading from YAML

Existing `media_player: - platform: yamaha_soundbar` entries in `configuration.yaml` are imported automatically, including their settings. Once the soundbar appears under Devices & services, remove the YAML block.

From version 3.1.9 or earlier, first remove `custom_components/linkplay` and change the platform in `configuration.yaml` from `linkplay` to `yamaha_soundbar`.

## SR-X40A (Linkplay A128 models)

Setup automatically recognizes the soundbar and selects the right API. English and German translations are included.

### Moving from `ha-yamaha-srx40a`

If you previously used [ha-yamaha-srx40a](https://github.com/SpaceRichard/ha-yamaha-srx40a), disable or remove its entry so that only one integration polls the soundbar, then add the soundbar through **Yamaha Soundbar**. Entities are not migrated automatically: this integration creates its own device and entities.

| Entity | Controls |
| --- | --- |
| Media player | Power, volume, mute, source (TV, HDMI, Bluetooth) and playback information |
| Switches | Clear voice, bass extension |
| Numbers | Subwoofer, surround left and surround right (-10 to 10) |
| Select | Sound program (Standard, Stereo, Movie, Game, All Mode) |
| Binary sensors | Whether the subwoofer and each surround speaker are connected |

Select **Configure** to add a separate power switch, volume slider and source select. The state is read every 15 seconds and shortly after each command. To change the IP address, add the soundbar again with the new address, and the existing entry is updated.

The options, entities and `yamaha_soundbar` actions described below are for the Linkplay A118 models (YAS-109, YAS-209, ATS-1090, ATS-2090). The actions have no effect on an SR-X40A.

## Options

Select **Configure** on the integration to change:

- **Source labels:** one `key: label` per line, for example `HDMI: Apple TV`. The default keys are `HDMI`, `optical` and `bluetooth`.
- **Common sources:** extra sources in the same format
- **Ignored sources:** sources to hide from the source list, one key or label per line
- **Volume step** and **announce volume increase**
- **Icecast metadata:** whether to read station names and song titles from radio streams
- **Wi-Fi Direct for multiroom** and **turn off device LED**
- **Last.fm API key:** used to look up cover art

## Entities

| Entity | Controls |
| --- | --- |
| Media player | Power, volume, playback, source and grouping |
| Switches | Clear voice, 3D surround, bass extension, mute |
| Number | Subwoofer volume (-4 to 4) |
| Selects | Input source, sound program |

A sound control is unavailable if the soundbar does not report that setting. Most of these values are also available as media player attributes: `clear_voice`, `surround`, `bass_extension`, `subwoofer_volume`, `power_saving` and `sound_program`.

## Actions

| Action | Purpose |
| --- | --- |
| `yamaha_soundbar.sound_settings` | Change several sound settings at once |
| `yamaha_soundbar.join`, `yamaha_soundbar.unjoin` | Group and ungroup players |
| `yamaha_soundbar.snapshot`, `yamaha_soundbar.restore` | Save and restore the current state, for example around an announcement |
| `yamaha_soundbar.preset` | Play a preset stored on the device |
| `yamaha_soundbar.play_track` | Play a track by name from the device's track list |
| `yamaha_soundbar.command` | Send a device command such as `TimeSync` or `Rescan` (administrators only) |

A snapshot or announcement stops Spotify, and only the volume is restored afterwards. Start Spotify again from the app.

`sound_settings` accepts `sound_program` (`music`, `sports`, `tv program`, `game`, `movie` or `stereo`), `subwoofer_volume` (-4 to 4), and the on/off fields `surround`, `clear_voice`, `bass_extension`, `mute` and `power_saving`:

```yaml
action: yamaha_soundbar.sound_settings
data:
  entity_id: media_player.my_sound_bar
  sound_program: movie
  clear_voice: true
  surround: true
```

To turn the soundbar on or off, use the media player's own power actions. `power_saving` is the raw device value: despite the name, `true` is on and `false` is standby.

## Troubleshooting

- **The soundbar is not discovered:** add it by IP address. Discovery does not normally cross VLANs or subnets.
- **Cannot connect:** check that the soundbar is powered, on the same network, and a supported model.
- **Something else:** open the integration's menu, select **Download diagnostics**, and attach the file to a [bug report](https://github.com/osk2/yamaha-soundbar/issues/new/choose). Host addresses, names, network details and API keys are left out.

## Running tests

The test dependencies pin Home Assistant 2024.11.0 and Python 3.12. For a fresh environment, use an installed Python 3.12 interpreter (often `python3.12` on macOS); skip environment creation if `.venv` already exists. Confirm the active environment reports Python 3.12.x:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python --version  # Confirm this reports Python 3.12.x
python -m pip install -r requirements_test.txt
ruff check tests
ruff format --check tests
python -m pytest
```

On macOS with a newer Xcode compiler, installing the historical `lru-dict` dependency may need:

```bash
CFLAGS="-Wno-error=incompatible-function-pointer-types" python -m pip install -r requirements_test.txt
```

## Credits

Thank you to everyone who has helped build and unify Yamaha Soundbar:

- [@osk2](https://github.com/osk2) for creating `yamaha-soundbar`, maintaining it for years, and guiding it into the official HACS default store.
- [@SpaceRichard](https://github.com/SpaceRichard) for reverse-engineering the SR-X40A API, creating [ha-yamaha-srx40a](https://github.com/SpaceRichard/ha-yamaha-srx40a) (version 0.6.1, MIT license — `custom_components/yamaha_soundbar/a128`), contributing German translations, testing on hardware, and co-maintaining A128 support.
- [@furenberger](https://github.com/furenberger) for UI setup, automatic discovery, the mute fix, and the Home Assistant test suite.
- [@lNikazzzl](https://github.com/lNikazzzl) for designing the entities behind the sound and source controls.
- [@catduckgnaf](https://github.com/catduckgnaf) for modernizing the integration, HACS review work, and bringing both soundbar families together in 4.0.
- [@tomasz8w](https://github.com/tomasz8w) and [@Noobalicious](https://github.com/Noobalicious) for bug reports and testing feedback.
- The HACS team for reviewing and welcoming the integration into the HACS default store.

This integration originally grew from [home-assistant-custom-components-linkplay](https://github.com/nagyrobi/home-assistant-custom-components-linkplay) by nagyrobi, Limych and nicjo814.

## License

This project is licensed under MIT license. See [LICENSE](LICENSE) file for details.
