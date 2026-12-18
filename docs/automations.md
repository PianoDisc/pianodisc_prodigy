# Automation examples

Working examples to copy and adapt. Entity IDs vary by installation — replace
`media_player.piano`, `binary_sensor.piano_busy` and the rest with your own.

> Every one of these makes an acoustic piano play out loud. Try new automations at a time
> and volume that suit the room.

## Play a song by name

The dependable way to play a specific song. Because it matches on the name, it keeps
working when the SD card contents change.

The requested song stops when it finishes. Set `continue_after: true` when the automation
should continue through the SD-card library after it.

```yaml
action: pianodisc_prodigy.play_song
target:
  entity_id: media_player.piano
data:
  song: Clair de Lune
```

Set a volume just for this song and put it back afterwards:

```yaml
action: pianodisc_prodigy.play_song
target:
  entity_id: media_player.piano
data:
  song: Clair de Lune
  volume: 45
  restore_volume_after: true
```

### Why not use the media browser?

Picking a song from the media browser saves the **file** it came from, so it stops working
if you rename or move that file on the SD card. A playlist picked there is saved by its
**position** in the list, so adding or removing playlists can make it point at another one.

For anything you're saving — a dashboard button, an automation, a script — name the song
with `play_song`, and choose playlists with the **Playlist** control.

## Get debug JSON

`pianodisc_prodigy.get_debug_info` returns the piano's live `debugJson` payload. Use it
when an automation needs to inspect raw device details or capture support information.
It is an on-demand read, not something Home Assistant polls in the background.

```yaml
action: pianodisc_prodigy.get_debug_info
target:
  entity_id: media_player.piano
response_variable: piano_debug
```

You can then use fields from `piano_debug` later in the same automation, for example in
a notification template.

## Morning music

```yaml
alias: Morning piano
triggers:
  - trigger: time
    at: "08:00:00"
conditions:
  - condition: state
    entity_id: binary_sensor.workday_sensor
    state: "on"
actions:
  - action: select.select_option
    target:
      entity_id: select.piano_playlist
    data:
      option: Morning
mode: single
```

The workday condition comes from Home Assistant's
[Workday integration](https://www.home-assistant.io/integrations/workday/). Leave it out
if you haven't set that up.

## Set the scene while the piano is playing

**Busy** follows the player system directly, so it turns on the moment a song
starts and off when it ends — a quicker trigger than waiting for the media player's state
to catch up.

```yaml
alias: Piano lighting
triggers:
  - trigger: state
    entity_id: binary_sensor.piano_busy
    to: "on"
actions:
  - action: light.turn_on
    target:
      entity_id: light.living_room
    data:
      brightness_pct: 40
      transition: 3
mode: single
```

To bring the lights back up when the piano finishes, add a second automation triggered on
the same entity going `to: "off"`. It waits about 10 seconds after playback stops before
it does, so short gaps between songs won't flicker your lights.

Requires [MQTT](mqtt.md).

## MIDI Show Control cues

MSC-enabled MIDI files can trigger automations without YAML on the piano itself. Cue N is
channel N. Each channel has a **Channel N** binary sensor (`GO` turns it on, `STOP` turns
it off) and a **Channel N cue** event that records every `GO`, `STOP`, and `FIRE`.

**The easy way is the blueprint.** It ties one channel to one target with three pickers,
handles GO, STOP, and FIRE, and is safe across restarts:

[![Import the show control blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPianoDisc%2Fpianodisc_prodigy%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fpianodisc_prodigy%2Fshow_control_channel.yaml)

The examples below are for people who want to write their own. Two rules apply to any
automation triggered by a channel:

- **Do not use `mode: single`** on an automation triggered by cues. Cues can arrive
  several times a second, and `single` drops every cue that lands while the previous one
  is still running. Use `mode: parallel` (or `queued` if order matters more than timing).
- **Exclude availability transitions** (`not_from` / `not_to` `unavailable`, `unknown`)
  so a restart or reload never fires a cue or switches things off.

```yaml
alias: Channel 1 lights
mode: parallel
triggers:
  - trigger: state
    entity_id: event.piano_show_control_channel_1_cue
    not_from: [unavailable, unknown]
    not_to: [unavailable, unknown]
actions:
  - choose:
      - conditions: "{{ trigger.to_state.attributes.event_type == 'go' }}"
        sequence:
          - action: scene.turn_on
            target:
              entity_id: scene.purple_wash
      - conditions: "{{ trigger.to_state.attributes.event_type == 'stop' }}"
        sequence:
          - action: light.turn_off
            target:
              entity_id: light.wall_wash_dimming
      - conditions: "{{ trigger.to_state.attributes.event_type == 'fire' }}"
        sequence:
          - action: scene.turn_on
            target:
              entity_id: scene.fog_burst
```

If you only need the on/off state, the binary sensor is simpler:

```yaml
alias: Channel 2 pump
triggers:
  - trigger: state
    entity_id: binary_sensor.piano_show_control_channel_2
    to: "on"
    id: go
  - trigger: state
    entity_id: binary_sensor.piano_show_control_channel_2
    from: "on"
    to: "off"
    id: stop
actions:
  - action: "switch.turn_{{ 'on' if trigger.id == 'go' else 'off' }}"
    target:
      entity_id: switch.fountain_pump
```

For every valid cue, including channels outside your configured range, Home Assistant
also fires the `pianodisc_prodigy_msc` bus event:

```yaml
triggers:
  - trigger: event
    event_type: pianodisc_prodigy_msc
    event_data:
      command: FIRE
      cue: "042"
```

A cue number may carry a fade: `3.040` is channel 3 with a 4.0 s fade (the digits after
the dot are tenths of a second). The cue event and the bus event both expose it as `fade`
in seconds, or `null` when the cue has none; `cue` is always the string as sent. FIRE cues
never carry a fade.

Its `device_id` is the piano's own device ID (the one in its MQTT topics and shown as the
model ID on the device page), not Home Assistant's device registry ID.

The same event carries `command: RESET` once a song has ended for good, or the piano went
offline or was powered off: `cue`, `channel` and `fade` are `null`. It fires after the
integration has confirmed the end (a pause or the gap before the next track never
produces one), or as soon as a Stop from Home Assistant reaches the piano. That makes it
the signal for an "everything off" automation; the **PianoDisc show reset** blueprint in
the README is built on it.

## Wait until the piano is ready before playing

A piano that's been powered off isn't ready the moment it appears on the network, and Home
Assistant reads its song library before accepting commands. If your automation switches the
piano on first, wait until the library is ready:

```yaml
alias: Evening piano
triggers:
  - trigger: time
    at: "18:30:00"
actions:
  - action: media_player.turn_on
    target:
      entity_id: media_player.piano
  - wait_template: "{{ is_state_attr('sensor.piano_status', 'library_status', 'Ready') }}"
    timeout: "00:03:00"
    continue_on_timeout: false
  - action: pianodisc_prodigy.play_song
    target:
      entity_id: media_player.piano
    data:
      song: Autumn Leaves
      volume: 40
mode: single
```

`media_player.turn_on` needs a [linked power outlet](../README.md#link-a-power-outlet).
Without one, drop that step and keep the wait.

## Stop at bedtime

```yaml
alias: Piano quiet hours
triggers:
  - trigger: time
    at: "22:00:00"
actions:
  - action: media_player.media_stop
    target:
      entity_id: media_player.piano
mode: single
```

## Don't start during quiet hours

Add this condition to any automation that plays:

```yaml
conditions:
  - condition: time
    after: "09:00:00"
    before: "21:00:00"
```

## Turn on shuffle

Shuffle is a playback setting on the piano:

```yaml
action: media_player.shuffle_set
target:
  entity_id: media_player.piano
data:
  shuffle: true
```

## Play a song for an occasion

The classic use for `volume` and `restore_volume_after` together: something that should be
louder than usual for a moment, without leaving the piano set that way afterwards.

A script fits this better than an automation, since you'll want to trigger it yourself
when the cake arrives:

```yaml
script:
  happy_birthday:
    alias: Happy Birthday on the piano
    sequence:
      - action: pianodisc_prodigy.play_song
        target:
          entity_id: media_player.piano
        data:
          song: Happy Birthday
          volume: 75
          restore_volume_after: true
```

It plays loudly enough to carry over a room full of people, then the volume goes back to
normal so the next thing that plays isn't at party level.

The same pattern works in reverse for a quieter moment:

```yaml
alias: Evening wind-down
triggers:
  - trigger: time
    at: "21:00:00"
conditions:
  - condition: state
    entity_id: media_player.piano
    state: idle
actions:
  - action: pianodisc_prodigy.play_song
    target:
      entity_id: media_player.piano
    data:
      song: Clair de Lune
      volume: 30
      restore_volume_after: true
mode: single
```

Both start a song from the beginning. A player piano can't play over itself, so if
something is already playing it will be replaced rather than resumed afterwards — which
is why the scheduled example checks that the piano is `idle` first, and why the birthday
script doesn't (there, interrupting is the point).

## Voice control

The media player works with Assist and other voice assistants once exposed under
**Settings → Voice assistants → Expose**. Naming the piano something a person would
actually say — "the piano" rather than "Prodigy II living room" — makes commands like
*"play the piano"* work naturally.

To make a specific song available by voice, build a script around `play_song` and expose
the script.

### Starting by voice works better than stopping

Worth knowing before you rely on it: **an acoustic piano is loud, and it is in the same
room as your microphone.**

Starting a song by voice is easy, because the room is quiet when you ask. Stopping or
pausing one is a different matter — the piano is playing while you speak, and a voice
assistant has to pick your wake word and command out of a live instrument a few feet away.
Expect it to mishear you, or miss you entirely. The louder the volume, the worse it gets.

So treat voice as a convenient way to *start* the piano, and make sure there is always
another way to stop it:

- a dashboard button or a wall tablet within reach
- the controls on the piano itself

This matters most in a showroom, lobby or other unattended installation, where the person
who wants the music to stop may not be the person who started it. Don't build a setup
whose only stop control is a voice command that has to compete with the piano.

> **The iQ App is not your stop button.** It controls its own playback and doesn't reach
> the automation path, so it won't stop a song Home Assistant or auto-play started. The
> one exception: opening the iQ App and connecting MIDI sends an off event, which stops
> auto-play and hands control to the app. That's a way to take over the piano, not a
> general-purpose stop.
>
> Music playing from the iQ App does turn **Busy** on, so automations that react to
> the piano playing will still fire — but Home Assistant won't know the song title.
