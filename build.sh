#!/bin/sh
# Requires llvm-mingw (i686) in PATH.
set -e
cd "$(dirname "$0")"
i686-w64-mingw32-clang -O2 -Wall -Wextra -fno-stack-protector -mno-sse -shared -static -s -o AppRecipes.BeatSync.asi beat_sync.c
