# Beat Sync

Fixes the timing of the lowrider and dance contests. In the original game, the first moves can come seconds too early and then jump back. With this add-on they come at the right time.

This is one part of [my custom GTA San Andreas mod set](https://github.com/Jorl17/gtasa-mods), the way in which I play the game.

## What you need

- GTA San Andreas **1.0 US** (`gta_sa.exe`). If you have the Steam or the Rockstar version, downgrade it to 1.0 US first.
- [Mod Loader](https://github.com/thelink2012/modloader) and an [ASI loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader).
- [llvm-mingw](https://github.com/mstorsjo/llvm-mingw), to build the add-on. There is no finished file to download yet.

## Install

1. Install everything under "What you need".
2. Download this repository and build the add-on, see [Build and tests](#build-and-tests). You get the file `AppRecipes.BeatSync.asi`.
3. Close the game. Make a new folder in `modloader`, for example `modloader/Beat Sync`, and copy `AppRecipes.BeatSync.asi` into it.
4. Start the game. Then open `AppRecipes.BeatSync.log`, which is in the same folder. The line `App Recipes Beat Sync 1.0.1: active.` means that the add-on works.

To remove the add-on, delete that folder.

I normally install my whole game with [App Recipes](https://github.com/Jorl17/app-recipes), my personal installer. You do not need it here.

## How it works

**The problem.** A song is played from a buffer with two halves. The game works out the position in the song from the half that was playing at the last refill, which is stored in `CAEStreamingChannel + 0x67`. Loading a new song fills both halves but leaves the value of the previous sound in that field. When the old value is 1, the position is one half of the buffer too far ahead, which is 3 seconds for a 32 kHz song. This lasts until the first refill. So it depends on the sound before the contest whether the mistake happens.

**The fix.** We set the field to 0 each time the buffer is filled for a new song.

### Addresses in gta_sa.exe 1.0 US

We read, call or change these addresses:

| Address | Name in the source | What it is |
|---|---|---|
| `0x4F2520` | `PATCH_ADDR` | in CAEStreamingChannel::Prepare, after the buffer is filled |
| `0x8AE560` | `REQUESTED_TRACK` | the last cutscene or contest song that was requested, which we read only for the log |

## Build and tests

Put the `bin` folder of [llvm-mingw](https://github.com/mstorsjo/llvm-mingw) in `PATH` and run this in a shell such as [Git Bash](https://git-scm.com/downloads):

    sh build.sh

`build.sh` builds only the add-on. The tests need the built `AppRecipes.BeatSync.asi` in the same folder.

- `test_beat_sync.py` runs the song code of your own `gta_sa.exe` in an emulator, with and without the add-on. You need [uv](https://docs.astral.sh/uv/), which downloads the [Python](https://www.python.org) packages unicorn and pefile:

      uv run --with unicorn --with pefile python test_beat_sync.py <gta_sa.exe>

- `test_load.c` loads the add-on and calls the changed code. No other files are necessary:

      i686-w64-mingw32-clang -O1 -static -Wl,--image-base=0x400000,--no-dynamicbase -o test_load.exe test_load.c
      test_load.exe

## Licence

GNU General Public License, version 3, see [LICENSE](LICENSE). GTA San Andreas belongs to Rockstar Games, and the other mods belong to their authors. This project has no connection to them.
