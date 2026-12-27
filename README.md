# Beat Sync

The first moves of the lowrider and dance contests come at the right time.

An add-on for GTA San Andreas. It is part of [my custom GTA San Andreas mod set](https://github.com/Jorl17/gtasa-mods), the way in which I play the game. That repository lists all the parts.

## What you need

- GTA San Andreas **1.0 US** (`gta_sa.exe`). Other versions have other addresses, and Steam and Rockstar copies must be downgraded first.
- [Mod Loader](https://github.com/thelink2012/modloader) and an [ASI loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader).

## Install

1. Install everything under "What you need".
2. Build the add-on, see "Build". There are no ready builds here yet.
3. Close the game and put the `.asi` file into a new folder in `modloader`, for example `modloader/Beat Sync/`.
4. Start the game. The `.log` file next to the add-on says whether it works. To remove the add-on, delete the file again.

I install my own setup with [App Recipes](https://github.com/Jorl17/app-recipes), my personal tool that puts a whole modded game together from a recipe. You do not need it for this add-on.

## Details

A plugin for GTA San Andreas 1.0 US. It fixes the first moves of the lowrider and dance contests coming seconds too early, and then jumping back.

### Cause

A song plays from a buffer with two halves. The game calculates the song position from the half that was playing at the last refill (`CAEStreamingChannel + 0x67`). This field keeps its value from the previous sound when a new song is loaded. When that value is 1, the position is 3 seconds ahead for a 32 kHz song, until the first refill. Whether this happens depends on the sound that played before.

### Fix

We set the field to 0 whenever the buffer is filled for a new song, at `0x4F2520`.

### Build and test

`sh build.sh` requires llvm-mingw (i686) in PATH.

`uv run --with unicorn --with pefile python test_beat_sync.py <gta_sa.exe>` runs the game's song code in an emulator, with and without the plugin.

`test_load.c` loads the built plugin and calls the patched code.

## Licence

GNU General Public License, version 3, see [LICENSE](LICENSE). GTA San Andreas belongs to Rockstar Games, and the other mods to their authors. This project has no connection to them.
