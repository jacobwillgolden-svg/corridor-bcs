# The noises of the cash register

They are in `frontend/src/hall/sounds/`, and `frontend/src/hall/Noises.tsx` says which one comes when. They are heard only while the microphone is
closed: on a loudspeaker a bell could pass for the caller. A refusal or a price that ran out makes no bell. The bell means one thing: it's sent.

The recordings are on Wikimedia Commons, all in the public domain.

| Recording | Maker | Used in |
| --- | --- | --- |
| [Wooden desk drawer](https://commons.wikimedia.org/wiki/File:Wooden_desk_drawer.ogg) | hugh, pdsounds.org | drawer-out, drawer-shut |
| [Metal box springs open](https://commons.wikimedia.org/wiki/File:Metal_box_springs_open.ogg) | stephan, pdsounds.org | drawer-out |
| [Rusty metal door clasp](https://commons.wikimedia.org/wiki/File:Rusty_metal_door_clasp.ogg) | stephan, pdsounds.org | the keys, tabs and crank, the bell's lever, drawer-shut, tube |
| [Putting down thin metal object](https://commons.wikimedia.org/wiki/File:Putting_down_thin_metal_object.ogg) | stephan, pdsounds.org | the tabs, drawer-shut |

The ring of the bell, the paper, the air in the tube and the hall around them are made in code.

# The telephone's dial, bell and receiver

They are in one file, `frontend/src/hall/dial/dial.mp3`, and `sounds.json` beside it says where each begins and how long it is. `frontend/src/hall/dial/sound.ts` puts them
together. They are recordings of real telephones from two old film sound libraries, the USC Cinema and the Sunset Editorial collections, on archive.org under CC0 1.0.

| Recording | Used in |
| --- | --- |
| R20-20, Pay Phone in Phone Booth ([Red Library: Communications](https://archive.org/details/Red_Library_Communications)) | the dial: catch, brush (the rasp as it's wound), stop, release, whirr, pulse, home |
| G19-02, Rotary Telephone Bell ([Gold Tape 19 and 20: Bells, Buzzers](https://archive.org/details/GOLD_TAPE_19_20_Bells_Buzzers)) | ring |
| R20-19, Lift and Hang Up Telephone Receiver ([Red Library: Communications](https://archive.org/details/Red_Library_Communications)) | down |

They were cut, freed of the rumble under them and made equally loud. The three rings are stretches of one bell, 0.63 seconds apart. In the recording a click comes every 103 to
116 milliseconds, and here every 100, as the dial in the picture runs: the purr between two clicks is a little shorter. Each digit is put together from ten such clicks, never
the same one twice in a row. The small room around all of it is made in code.
