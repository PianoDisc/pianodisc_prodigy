# Entity reference

The integration creates one **PianoDisc Prodigy II** device. Everything below belongs to
it.

Entity IDs vary — Home Assistant builds them from the name you gave the piano and the area
it's in. The examples here use `media_player.piano`; substitute your own.

## Piano (media player)

The main control surface. Shows what's playing, how far through it is, and the volume.

**Supports:** play, pause, stop, next track, previous track, volume set, volume up/down,
mute, shuffle, and browsing the SD-card library.

**Previous track** restarts the current song when it is more than a few seconds in,
and goes back a song otherwise, like most media players. Inside a playlist or AutoPlay
run it always goes back a song, so the run is not interrupted.

**Stop** is not shown by Home Assistant's media-control card when a player supports
pause; use the `media_player.media_stop` action, or a Tile card with the media
playback feature, if you need it on a dashboard.

Power on/off appears only when you've [linked a power outlet](../README.md#link-a-power-outlet).

### States

| State | Meaning |
|---|---|
| Playing | A song is playing |
| Paused | Playback is paused, or was stopped part-way |
| Idle | Connected, nothing playing |
| Off | Powered down through a linked outlet |
| Unavailable | Powered off, unreachable, or still starting up |

While the piano is starting up, the now-playing line reads **Preparing piano…**, then
**Syncing library…** while Home Assistant reads the SD card. Between songs, or just after
you start one, it can briefly read **Loading…** until the piano reports the new title.

### Browsing the library

The media browser shows **All songs** and **Playlists**, both read from the piano's SD
card. Selecting a song plays it immediately.

> A song chosen this way is saved by its file on the SD card, and a playlist by its
> position in the list. Renaming a file, or adding and removing playlists, can break a
> saved reference. For anything you're keeping — a dashboard button, an automation — use
> the `play_song` action and name the song instead. See
> [automation examples](automations.md).

### Attributes

While playing, the media player also reports `track_index` and `track_total` — the song's
position within the current list and how many songs it holds.

## Playlist (select)

Lists the playlists on the SD card. Choosing one starts it playing right away.

Unavailable when the piano hasn't reported any playlists — either because it's offline, or
because there are none yet. Create playlists with the **PianoDisc Playlists** card on a dashboard;
see [SD card, MIDI files and playlists](sd-card.md).

## Busy (binary sensor)

`on` while the player system is playing — that is, while the piano is driving its own
keys — and `off` otherwise. Those are the literal state values to use in automations and
templates.

The piano reports this straight from its SD player, so it changes the moment playback
starts or stops. That makes it the most immediate signal the integration receives, and
it's what lets Home Assistant show the piano as playing without waiting for the next
status update.

**Requires MQTT.** Without a broker it reports unknown, because the piano publishes this
over MQTT only. See [Adding MQTT](mqtt.md).

The integration holds it on for about 10 seconds after playback stops, so short gaps
between songs don't make it flicker.

> **This is not a key sensor.** It reports that the player system is actuating the keys.
> It does not detect a person playing the piano by hand.

It turns on for anything that drives the keys, including music played from the iQ App —
though in that case Home Assistant knows only that the keys are moving, not what's
playing. See [the piano is playing but Home Assistant shows no song](troubleshooting.md#the-piano-is-playing-but-home-assistant-shows-no-song).

## Single play (switch)

On by default. When on, directly selecting a song (Browse Media, search, the library
card, or the `play_song` action) plays that one song and stops. When off, a song pick
plays on through the SD card from that song.

The switch is always available. When the piano is idle it shows the mode the next song
pick will use, and an automation can set it before starting a song. While a song from
the SD card is playing or paused it mirrors the piano's live flag, and flipping it
changes what happens when the current song ends. Setting the media player's repeat
control to **all** or **one** during a song turns it off for that song. The mode is
remembered across Home Assistant restarts.

Playlists and AutoPlay are not affected; they always play through.

## AutoPlay (sub-device)

AutoPlay starts a playlist by itself after the piano powers up, for showrooms and
hospitality settings. Its four settings live on their own device under the piano:

| Entity | Type | Meaning |
|---|---|---|
| **Enabled** | switch | Start the AutoPlay playlist after power-up |
| **Playlist** | select | Which playlist AutoPlay plays |
| **Playback order** | select | The playlist's default order, sequence, or shuffle |
| **Loop** | switch | Start the playlist again when it ends |

The settings are stored on the piano's SD card and take effect at the next power-up.
They are unavailable until the piano has finished its library sync.

## Show Control (sub-device)

When MQTT is available, the piano can turn MIDI Show Control cues embedded in a MIDI file
into Home Assistant automation triggers. Cue number N is channel N, and each channel has
two entities:

| Entity | Type | Meaning |
|---|---|---|
| **Channel N** | binary sensor | `on` after a `GO` cue, `off` after `STOP` |
| **Channel N cue** | event | Every cue that reached the channel, in order. Event type `go`, `stop`, or `fire`, with the cue number in the `cue` attribute and the channel's live state in `channel_on` |

Automations trigger on the cue event; the binary sensor is for dashboards and
conditions. The event entity's history is also the quickest way to check what a cue file
actually sent.

Choose the number of channels in the integration's **Options** (`msc_channels`, default
8; 0 removes these entities). Channel states turn off a few seconds after a song ends or
the piano goes offline, and at once when Stop is pressed in Home Assistant; pausing does
not reset them. They are not restored after a Home Assistant restart. Without MQTT,
channel binary sensors show unknown.

To tie a channel to a light, scene, or script, import the
[show control blueprint](../README.md#show-control-lights-and-effects-that-follow-the-music).

## Library (sensor)

How many songs Home Assistant has found on the SD card, with a `scanning` attribute that
is `true` while a scan is running.

This reflects Home Assistant's cached list, not the piano's current state, so it stays
available even when the piano is powered off — it's telling you what was last read.

A scan runs automatically when the piano finishes starting up, and whenever you press
**Refresh library**. A full scan of a large card takes around 30 seconds; the count climbs
as it goes.

*Diagnostic entity — hidden from dashboards by default.*

## Status (sensor)

Whether the piano has finished its startup work and is safe to play.

A player piano isn't ready the instant it appears on the network — it prepares its MIDI
and playback systems first. Waiting for this to become `ready` before triggering playback is
the reliable way to automate a piano that gets powered on and off.

| Shown as | Value in automations | Meaning |
|---|---|---|
| Ready | `ready` | Safe to play |
| Warming up | `warming_up` | Still starting |
| Offline | `offline` | Powered off or unreachable |
| No SD card | `no_sd` | No SD card detected |
| Fault | `fault` | The SD card could not be read |

*Diagnostic entity — hidden from dashboards by default.*

## Wi-Fi signal (sensor)

The piano's Wi-Fi RSSI in dBm, with SSID and Bluetooth name attributes. Enable it when
you need signal history for intermittent dropouts.

*Diagnostic entity — disabled by default.*

## Refresh library (button)

Re-scans the SD card. Press it after adding or removing songs.

The scan runs in the background and posts a notification that tracks its progress, so you
can carry on using Home Assistant while it works.

*Diagnostic entity.*

## Refresh device info (button)

Re-reads the piano's debug information: serial number, hardware version, Wi-Fi signal,
SSID, and Bluetooth name. These are otherwise read once when the piano comes online.

*Diagnostic entity.*

## Stop (button)

Stops the current SD-card MIDI playback. Use it to stop from a dashboard. Home Assistant
2026.12 and newer also show Stop in the media player dialog; older versions show only
Pause there. Automations and scripts can use either this button or
`media_player.media_stop`.

## Reboot (button)

Restarts the piano. Playback stops.

*Diagnostic entity — hidden from dashboards by default.*

## Audio firmware / MIDI firmware (update)

The Prodigy II runs two separate firmwares that are versioned independently. Each entity
shows the installed version and whether a newer one is available.

These are **read-only indicators**. Firmware is installed on the piano itself, not from
Home Assistant — see
[Update the piano's firmware](../README.md#update-the-pianos-firmware).

The Prodigy II runs its two engines as a matched pair, so both are updated together,
audio engine first. After an update, confirm the versions on the piano's LCD screen
under **Info → Version**, or press **Refresh device info** to have Home Assistant re-read
them.

Both stay available when the piano is offline, since they report the last known versions
rather than live state.

## Playlist editing

Not an entity — the **PianoDisc Playlists** custom card edits the piano's playlists from
any dashboard. See [SD card, MIDI files and playlists](sd-card.md).

## Actions

### `pianodisc_prodigy.play_song`

Plays a song by name and stops after that song by default.

| Field | Required | Description |
|---|---|---|
| `song` | Yes | Name of the song. Matched against the library — an exact match wins, otherwise the first song containing this text |
| `volume` | No | Volume 0–100 to set before playing |
| `restore_volume_after` | No | Return to the previous volume when the song ends. Needs `volume`. Default `false` |
| `continue_after` | No | Keep playing the SD-card library after this song instead of stopping. Default `false` |

Raises an error if no song matches, so a failing automation is visible in the logs rather
than silently doing nothing.

### `pianodisc_prodigy.get_debug_info`

Returns the piano's live `debugJson` payload to an automation through
`response_variable`. It is useful for advanced automations and support diagnostics.

See [automation examples](automations.md#get-debug-json).

### Standard media player actions

These work as usual: `media_play`, `media_pause`, `media_stop`, `media_next_track`,
`media_previous_track`, `volume_set`, `volume_up`, `volume_down`, `volume_mute`,
`shuffle_set`, `play_media` and `browse_media`.

`repeat_set` works while the piano is playing from **All songs**. A playlist uses its own
repeat setting instead.

`turn_on` and `turn_off` work only when you've
[linked a power outlet](../README.md#link-a-power-outlet).

These are **not** supported, because the piano has no equivalent:
`select_source`, `media_seek`, `clear_playlist`, and the `join` / `unjoin` grouping
actions.

## When entities are unavailable

A piano is not a device that stays on. **Unavailable usually means "powered off", not
"broken"** — that's expected and not an error.

The exceptions are the entities that deliberately stay available because they report
cached information rather than live state: **Library**, **Status**, **Audio firmware**
and **MIDI firmware**.
