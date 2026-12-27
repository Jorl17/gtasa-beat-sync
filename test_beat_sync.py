"""Run the song code of gta_sa.exe with our compiled plugin, in an emulator.

    uv run --with unicorn --with pefile python test_beat_sync.py <gta_sa.exe>

We load a 32 kHz song into a channel that has a leftover value from the
previous sound, play it, and compare the position the game calculates with the
real one. Only the sound buffer, the decoder and the clock are simulated.
"""
import struct
import sys
from pathlib import Path

import pefile
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP

HALF = 0x60000
RATE = 32000
CHANNEL, STUBS, STACK, SOUND, OBJECTS = 0x20000000, 0x21000000, 0x22000000, 0x23000000, 0x24000000
PLUGIN = Path(__file__).with_name("AppRecipes.BeatSync.asi")
u32 = lambda v: struct.pack("<I", v & 0xFFFFFFFF)


def map_image(mu, path, base=None):
    pe = pefile.PE(path)
    if base:
        pe.relocate_image(base)
    base = base or pe.OPTIONAL_HEADER.ImageBase
    mu.mem_map(base, (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFFF) & ~0xFFFF)
    for s in pe.sections:
        mu.mem_write(base + s.VirtualAddress, bytes(s.get_data()[: s.Misc_VirtualSize or None]))
    return pe, base


class Game:
    def __init__(self, exe, patched):
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_32)
        map_image(mu, exe)
        for a, n in ((CHANNEL, 0x100000), (STUBS, 0x10000), (STACK, 0x100000), (SOUND, 0x100000), (OBJECTS, 0x10000)):
            mu.mem_map(a, n)
        self.stubs, self.clock, self.cursor, self.decoded = {}, 100000, 0, 0
        sound = {0x10: (self.get_position, 3), 0x2C: (self.lock, 8), 0x44: (self.ok, 2), 0x34: (self.ok, 2),
                 0x48: (self.ok, 1), 0x4C: (self.ok, 5)}
        decoder = {0x04: (self.fill, 2), 0x0C: (self.time, 0), 0x14: (lambda: RATE, 0), 0x18: (self.ok, 1)}
        self.obj(OBJECTS, OBJECTS + 0x100, sound)
        self.obj(OBJECTS + 0x40, OBJECTS + 0x200, decoder)
        self.replace(0x4D9E80, self.now, 0)
        self.replace(0x4D7BD0, self.ok, 0)
        if patched:
            self.install()
        mu.hook_add(UC_HOOK_CODE, self.on_code)
        mu.mem_write(CHANNEL, u32(0x85F3F0))
        mu.mem_write(CHANNEL + 8, u32(OBJECTS))
        mu.mem_write(CHANNEL + 0x3C, u32(RATE) * 2)
        mu.mem_write(CHANNEL + 0x68, u32(CHANNEL + 0x6C))
        mu.mem_write(CHANNEL + 0x60074, u32(-6))

    def obj(self, at, table, methods):
        self.mu.mem_write(at, u32(table))
        for offset, (function, args) in methods.items():
            stub = STUBS + 16 * len(self.stubs)
            self.stubs[stub] = (function, args)
            self.mu.mem_write(table + offset, u32(stub))

    def replace(self, address, function, args):
        self.stubs[address] = (function, args)

    def install(self):
        """Write the jump the plugin writes, to the hook in the built plugin."""
        pe, base = map_image(self.mu, str(PLUGIN), 0x30000000)
        code = next(s for s in pe.sections if s.Name.startswith(b".text"))
        hook = base + code.VirtualAddress + code.get_data().index(bytes.fromhex("609c56e8"))
        for entry in pe.DIRECTORY_ENTRY_IMPORT:
            for f in entry.imports:
                stub = STUBS + 16 * len(self.stubs)
                self.stubs[stub] = (self.no_import(f.name), 0)
                self.mu.mem_write(f.address - pe.OPTIONAL_HEADER.ImageBase + base, u32(stub))
        original = bytes(self.mu.mem_read(0x4F2520, 9))
        assert original == bytes.fromhex("885e63885e62885e45"), original.hex()
        # Skip the log, which is the only part that calls Windows.
        self.mu.mem_write(0x4F2520, b"\xE8" + u32(hook - 0x4F2525) + b"\x90" * 4)
        self.replace_log(base, hook)

    def replace_log(self, base, hook):
        song_loaded = hook + 3 + 5 + struct.unpack("<i", self.mu.mem_read(hook + 4, 4))[0]
        body = bytes(self.mu.mem_read(song_loaded, 0x100))
        i = body.index(b"\xE8")
        write_log = song_loaded + i + 5 + struct.unpack_from("<i", body, i + 1)[0]
        self.replace(write_log, self.logged, 0)

    def no_import(self, name):
        def fail():
            raise AssertionError(f"unexpected call to {name}")
        return fail

    logged_lines = 0

    def logged(self):
        self.logged_lines += 1
        return 0

    def arg(self, n):
        return struct.unpack("<I", self.mu.mem_read(self.mu.reg_read(UC_X86_REG_ESP) + 4 + 4 * n, 4))[0]

    def on_code(self, mu, address, size, _):
        if address in self.stubs:
            function, args = self.stubs[address]
            result = function()
            esp = mu.reg_read(UC_X86_REG_ESP)
            back = struct.unpack("<I", mu.mem_read(esp, 4))[0]
            mu.reg_write(UC_X86_REG_EAX, result & 0xFFFFFFFF)
            mu.reg_write(UC_X86_REG_EDX, 0)
            mu.reg_write(UC_X86_REG_ESP, esp + 4 + 4 * args)
            mu.reg_write(UC_X86_REG_EIP, back)

    def ok(self):
        return 0

    def now(self):
        return self.clock

    def time(self):
        return int(self.decoded / (RATE * 4) * 1000)

    def fill(self):
        self.decoded += self.arg(1)
        return self.arg(1)

    def get_position(self):
        self.mu.mem_write(self.arg(1), u32(self.cursor))
        return 0

    def lock(self):
        size = 2 * HALF if self.arg(7) == 2 else self.arg(2)
        self.mu.mem_write(self.arg(3), u32(SOUND + self.arg(1)))
        self.mu.mem_write(self.arg(4), u32(size))
        return 0

    def call(self, address, *args):
        esp = STACK + 0x80000
        self.mu.mem_write(esp, u32(STUBS + 0xFFF0) + b"".join(map(u32, args)))
        self.mu.reg_write(UC_X86_REG_ESP, esp)
        self.mu.reg_write(UC_X86_REG_ECX, CHANNEL)
        self.mu.emu_start(address, STUBS + 0xFFF0)
        v = self.mu.reg_read(UC_X86_REG_EAX)
        return v - (1 << 32) if v >> 31 else v

    def worst_error(self, leftover, seconds=20):
        self.mu.mem_write(CHANNEL + 0x67, bytes([leftover]))
        self.call(0x4F23D0, OBJECTS + 0x40, 0, 1)
        self.mu.mem_write(CHANNEL + 0x60074, u32(-1))
        self.mu.mem_write(CHANNEL + 0x5C, u32(1))
        errors = []
        for ms in range(0, seconds * 1000, 20):
            self.clock = 200000 + ms
            self.cursor = ms * RATE // 1000 * 4 % (2 * HALF)
            self.call(0x4F2550)
            errors.append((abs(self.call(0x4F19E0) - ms), ms))
        wrong = [ms for e, ms in errors if e > 100]
        return max(errors)[0], (wrong[-1] + 20 if wrong else 0)


failures = 0
for patched in (False, True):
    for leftover in (0, 1):
        game = Game(sys.argv[1], patched)
        error, until = game.worst_error(leftover)
        expected_wrong = not patched and leftover == 1
        good = (error > 100) == expected_wrong and (not patched or game.logged_lines == 1)
        failures += not good
        print(f"{'ok  ' if good else 'FAIL'} {'with' if patched else 'without'} the plugin, leftover {leftover}: "
              f"position wrong by up to {error} ms, until {until} ms into the song")
print(failures, "failures")
sys.exit(failures != 0)
