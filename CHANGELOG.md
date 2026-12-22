# Changelog

## v0.2.2 - 2026-12-22

- The playlist card's **Sort** menu offers **Sequence** and **Shuffle**. A playlist that plays
  in order no longer shows as Shuffle.
- Changing the options reloads the integration once instead of twice, and three warnings about
  outdated calls no longer appear in the log on Home Assistant 2026.12.
- With MQTT, the integration no longer restarts itself the first time it hears from a piano
  that was added by hand.
- The install steps cover the Marketplace built into Home Assistant 2026.11 and newer.
- Corrects the documentation: the "wait until the piano is ready" example never ran, and the
  notes on saved songs, repeat, play order and the Stop button were out of date.

## v0.2.1 - 2026-10-08

- **Voice control of piano power.** The linked power outlet's own entity is hidden by default
  and its voice-assistant exposure moves to the piano's media player, so "turn on the piano"
  works even when the outlet shares the piano's name. The new option **Hide the outlet's own
  entity** turns this off.
- Fixes the deprecated `via_device` warning on the Show Control and AutoPlay devices.
- The minimum Home Assistant version is now 2026.8.
- Released under the Apache License 2.0 (see `LICENSE`).
- The integration is set up from the UI only, and Home Assistant now says so: a
  `pianodisc_prodigy:` entry in `configuration.yaml` is reported as unsupported.

## v0.2.0 - 2026-09-25

- **Beta.** The integration moves from alpha to beta. The README explains how to update
  the piano's firmware and how to join the firmware beta.
- The **MIDI firmware** entity recommends MIDI engine 1.4.5 (audio engine 0.5.1).
- Adds the **PianoDisc MSC cue** blueprint with an import button: one automation per
  show-control channel, with On, Off, and flash-length inputs.
- Show control: one cue event per channel carrying GO, STOP, and FIRE, plus a channel
  binary sensor.
- Groups the AutoPlay settings on a sub-device; adds a **Refresh device info** button.
- Fixes an unload crash that left every entity unavailable after a reload.
- Previous track restarts the current song when more than 3 s in.
- `play_song` with `restore_volume_after` now puts the volume back when the song ends
  instead of immediately after the play command.
- A play command sent while the piano is off waits for the piano to become ready
  before playing.
- MQTT discovery accepts any readiness word, so a piano on the broker is offered as a
  discovered device.
- Status sensor: adds **Fault** (SD-card scan failed); options are lowercase and
  words no firmware sends are gone.
- Fades: a cue number of the form `N.FFF` carries a fade of FFF tenths of a second
  (authored in the cue editor). The cue event exposes it as `fade`, and the blueprint
  ramps lights and scenes that support transitions over it: GO up, STOP down. A plain
  cue switches at once; FIRE never fades.
- Blueprint: STOP on a channel whose On is a scene now turns off the lights and switches
  the scene contains (with the cue's fade) when Off is empty. A scene cannot be turned
  off, so such a channel never went dark before. Looks that share a fixture follow
  "newest look owns it": a STOP leaves alone anything a scene activated since has
  claimed, so "GO pink, STOP white" ends pink instead of dark.
- Adds the **PianoDisc show reset** blueprint: activate an "everything off" scene when a
  song ends and, optionally, when the next one starts. Backed by a new `RESET` command
  on the `pianodisc_prodigy_msc` bus event, published once per confirmed show end.
  A Stop sent from Home Assistant (Stop button or media-player Stop) resets at once
  instead of waiting out the confirm window; pause still never resets.
- The **Stop** button works while the piano is starting up: a press before the piano
  reports ready is held and sent the moment it is.
- Single Play switch is always available, so automations can set it while the piano
  is off.
- Declares `http` and `frontend` as dependencies; default album art is the PianoDisc
  wordmark.

## v0.1.5 - 2026-09-07

- Adds **Single Play** (default on): a directly chosen song plays and then stops;
  `play_song` accepts `continue_after` to keep going through the library.
- Adds a dedicated **Stop** button and stop logic for dashboards that hide the
  media-player Stop control.
- Adds the `get_debug_info` action, which returns the piano's live debug payload for
  automations, and more device information on the device page.
- Cards no longer register themselves through Lovelace resource storage and are
  removed cleanly on uninstall; fixes the card editor going blank and the compact
  playlist card title.
- Both custom cards now show in HTTP-only mode.
- Reads the device ID from the piano over HTTP instead of the network MAC.

## v0.1.4 - 2026-09-02

- Adds MIDI Show Control (MSC) channels and FIRE events for MIDI files authored with
  the PianoDisc MSC Cue Editor.
- Replaces the three sidebar panels: the library is browsed through the media
  player, AutoPlay is a set of device entities, and playlists are a custom
  **Piano Playlist** dashboard card. A **Piano Library** card is added as well, with
  search and a visual editor.
- Raises the minimum Home Assistant version.

## v0.1.3 - 2026-08-27

- Adds startup readiness and initial library-sync states, so controls wait until the
  piano and its SD-card library are safe to use.
- Adds cached library and playlist loading, a searchable **Piano Library** sidebar,
  and shared manual refresh for songs and playlists.
- Adds the **Piano AutoPlay** workspace and models the piano's all-songs, playlist,
  shuffle, and repeat behaviors in Home Assistant.
- Adds safer, faster path-based song selection and improved media metadata.
- Adds optional independent smart-outlet power control, device IP display, native
  diagnostics download, and device-card firmware-version updates.
- Makes MQTT the preferred live transport while retaining HTTP fallback.
