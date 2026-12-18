# Yamaha Soundbar

This component allows you to control Yamaha soundbar.

Tested on Yamaha YAS-109 & YAS-209, any Yamaha soundbar based on Linkplay A118 should be supported as well. (These include ATS-1090, ATS-2090, SR-X40A, SR-X50A, ATS-X500, Please make an issue in Github if you have a different model and it's not working, or even better if it is, so we can update the compatibility list.)

## Installation

#### 1. Install custom component
 - Using HACS
 - Install manually: copy all files in `custom_components/yamaha_soundbar` to your `<config directory>/custom_components/yamaha_soundbar/` directory.

#### 2. Restart Home Assistant.
#### 3. Add Yamaha Soundbar from Settings > Devices & services > Add integration.

If Home Assistant discovers a supported LinkPlay soundbar, confirm the discovered device. Otherwise, select Yamaha Soundbar and enter its host or IP address.

### Configuration

Existing YAML platform configuration is imported into Home Assistant integration entries on startup. After confirming the imported entries, remove the old `media_player` platform block from `configuration.yaml`.

Use the integration's **Configure** action to edit source labels, volume step, Icecast metadata, multiroom behavior, LED behavior, and the optional Last.fm API key.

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
