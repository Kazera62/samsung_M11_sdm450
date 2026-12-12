# Kernel features

## KCAL color control

- Source: `drivers/video/fbdev/msm/mdss_mdp_kcal_ctrl.c`. Kconfig: `CONFIG_FB_MSM_MDSS_KCAL_CTRL=y`.
- Based on [savoca/kcal](https://github.com/savoca/kcal) and the Linux 4.4 variant in [PrimoDev23/kernel_xiaomi_whyred](https://github.com/PrimoDev23/kernel_xiaomi_whyred), reworked for MDP v1.7 post-processing.
- Sysfs directory: `/sys/devices/platform/kcal_ctrl.0/`.

| Node | Values | Default | Effect |
|---|---|---|---|
| `kcal` | `R G B`, each 0-256 | `256 256 256` | Channel gain; raised to `kcal_min` if lower |
| `kcal_min` | 0-256 | 35 | Lower limit for the channel gains |
| `kcal_enable` | 0 or 1 | 1 | `0` disables the blocks KCAL has configured |
| `kcal_sat` | 224-383, or 128 | 255 | Global saturation |
| `kcal_hue` | 0-1536 | 0 | Global hue |
| `kcal_val` | 128-383 | 255 | Global value |
| `kcal_cont` | 128-383 | 255 | Global contrast |

```sh
cd /sys/devices/platform/kcal_ctrl.0
echo "256 240 220" > kcal
```

### Behavior

- Nothing is programmed at boot. A color block is touched only after a related node is written, and only the picture adjustment fields that were written are enabled.
- A change takes effect with the next displayed frame. Writes made before the display pipeline is ready are applied on the next unblank.
- Settings are not saved across reboots.
- KCAL shares the PCC and picture adjustment blocks with the ROM (for example night light or display color modes). Whichever writes last wins, and `kcal_enable=0` disables the block rather than restoring the ROM setting.
- `kcal_invert` is not provided.
- Value ranges follow the upstream KCAL interface.

## Sound control

- Source: `techpack/audio/asoc/codecs/sdm660_cdc/msm-digital-cdc-legacy.c`. Config: `CONFIG_SOUND_CONTROL=y` in `techpack/audio/config/sdm450auto.conf`.
- Adjusts the digital gain of the internal audio codec.
- Sysfs directory: `/sys/kernel/sound_control/`.

| Node | Values | Default | Effect |
|---|---|---|---|
| `headphone_gain` | `L R`, each -84 to 20 | codec default | Digital gain of the left and right headphone channels (RX1, RX2) |
| `mic_gain` | -10 to 20 | codec default | Digital gain of microphone decimators 1 and 2 (TX1, TX2) |
| `speaker_gain` | -10 to 20 | codec default | Digital gain of the speaker path (RX3) |

```sh
cd /sys/kernel/sound_control
echo "4 4" > headphone_gain
echo 6 > mic_gain
```

### Behavior

- Reading a node returns the current register values: two numbers for `headphone_gain`, one for the others.
- A value outside the accepted range resets that gain to `0`. Input that is not a number is rejected with `EINVAL`.
- The nodes are available once the codec has registered; before that, reads and writes return `ENODEV`.
- Settings are not saved across reboots.
- While sound control is enabled, the mixer controls `DEC1 Volume`, `DEC2 Volume`, `RX1 Digital Volume`, `RX2 Digital Volume` and `RX3 Digital Volume` are not registered, so the audio HAL does not change these gains through ALSA.
