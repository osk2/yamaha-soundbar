[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)

# Yamaha Soundbar

This component allows you to control Yamaha soundbar.

Tested on the Yamaha YAS-109 and YAS-209. Other Linkplay A118 soundbars, including the ATS-1090 and ATS-2090, may also work; please report your experience in an issue.

The SR-X40A, SR-X50A and ATS-X500 use a different Linkplay API and are not supported by this integration. For the SR-X40A, see [ha-yamaha-srx40a](https://github.com/SpaceRichard/ha-yamaha-srx40a); that project has not verified the other models.

MusicCast models such as the YAS-706 can use Home Assistant's built-in [Yamaha MusicCast integration](https://www.home-assistant.io/integrations/yamaha_musiccast/).

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=osk2&repository=yamaha-soundbar&category=integration)

#### 1. Install custom component
 - Using HACS
 - Install manually: copy all files in `custom_components/yamaha_soundbar` to your `<config directory>/custom_components/yamaha_soundbar/` directory.

#### 2. Restart Home-Assistant.
#### 3. Add Yamaha Soundbar from Settings > Devices & services > Add integration.

If Home Assistant discovers a supported LinkPlay soundbar, confirm the discovered device. Otherwise, select Yamaha Soundbar and enter its host or IP address.

## Upgrading from version 3.1.9 and earlier.

If you are upgrading from version 3.1.9 or earlier:
#### 1. You will need to remove the old integration which is /custom_components/linkplay/ and then install the new integration.
#### 2. You will need to update the platform configuration to `yamaha_soundbar` from `linkplay` in your `configuration.yaml` file.

### Configuration

Devices are configured through the Home Assistant UI. The integration validates the device before creating its entry and uses the device name when available.

When upgrading an installation that already has `media_player: - platform: yamaha_soundbar` in `configuration.yaml`, Home Assistant imports its host, name, UUID, and settings into integration entries. After confirming the imported entries, remove the old YAML platform block.

Use the integration's **Configure** action to edit source labels, volume step, Icecast metadata, multiroom behavior, LED behavior, and the optional Last.fm API key.

### Controls

Each soundbar also gets these entities on its device page:
- Switches: clear voice, 3D surround, bass extension and mute
- Number: subwoofer volume (-4 to 4)
- Selects: input source and sound program

A sound control is unavailable if the soundbar does not report that setting.

### Sound settings service

Use `yamaha_soundbar.sound_settings` to set one or more sound options in a single call.

Available fields:
- `sound_program` (string)
- `subwoofer_volume` (integer, -4 to 4)
- `surround` (boolean)
- `clear_voice` (boolean)
- `bass_extension` (boolean)
- `mute` (boolean)
- `power_saving` (boolean)

Example:

```yaml
action: yamaha_soundbar.sound_settings
data:
  entity_id: media_player.my_sound_bar
  sound_program: movie
  clear_voice: true
  surround: true
```

Current sound settings are exposed as media player attributes (`clear_voice`, `surround`, `bass_extension`, `subwoofer_volume`, `power_saving`, `sound_program`) for template entities and automations.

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

## Todo

1. Validate autodiscovery across supported soundbar models.
2. Add on/off support.
3. Add other API features.

## License

This project is licensed under MIT license. See [LICENSE](LICENSE) file for details.
