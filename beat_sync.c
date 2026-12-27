/* App Recipes Beat Sync, a plugin for San Andreas 1.0 US.
 *
 * Fixes the first moves of the lowrider and dance contests coming seconds too
 * early. A song plays from a buffer with two halves. The game calculates the
 * song position from the half that was playing at the last refill, stored in
 * CAEStreamingChannel + 0x67. Loading a song fills both halves, but this field
 * keeps its value from the previous sound. When that value is 1, the position
 * is one half of the buffer (3 s for a 32 kHz song) ahead until the first
 * refill. We set the field to 0 whenever the buffer is filled for a new song.
 */
#include <windows.h>
#include "plugin_log.h"
#include <stdarg.h>
#include <stdio.h>

#define PATCH_ADDR      0x4F2520u   /* in CAEStreamingChannel::Prepare, after the buffer is filled */
#define PLAYING_HALF    0x67
#define REQUESTED_TRACK 0x8AE560u   /* CAECutsceneTrackManager: the last cutscene or contest song requested */
#define MAX_SONG_LINES  300

/* mov [esi+63h], bl / mov [esi+62h], bl / mov [esi+45h], bl. bl is 0. */
static const unsigned char ORIGINAL[9] = { 0x88, 0x5E, 0x63, 0x88, 0x5E, 0x62, 0x88, 0x5E, 0x45 };

static char g_log_path[MAX_PATH];

static void write_log(const char *format, ...)
{
    va_list args;
    va_start(args, format);
    plugin_log_v(g_log_path, format, args);
    va_end(args);
}

__attribute__((used)) static void __cdecl song_loaded(unsigned char *channel)
{
    static int lines;
    const int leftover = channel[PLAYING_HALF];
    channel[0x63] = channel[0x62] = channel[0x45] = 0;
    channel[PLAYING_HALF] = 0;
    if (lines++ < MAX_SONG_LINES)
        write_log("Song loaded. Last contest or cutscene song requested: %d. Half left over from the previous sound: %d%s.",
                  *(const int *)REQUESTED_TRACK, leftover, leftover ? ", corrected" : "");
}

__declspec(naked) static void hook(void)
{
    __asm__("pushal\n\tpushfl\n\tpushl %esi\n\tcall _song_loaded\n\taddl $4, %esp\n\tpopfl\n\tpopal\n\tret");
}

BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID reserved)
{
    unsigned char *at = (unsigned char *)PATCH_ADDR;
    DWORD old;
    (void)reserved;
    if (reason != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(module);
    GetModuleFileNameA(module, g_log_path, MAX_PATH);
    char *dot = strrchr(g_log_path, '.');
    if (!dot) return TRUE;
    lstrcpyA(dot, ".log");
    DeleteFileA(g_log_path);
    if (memcmp(at, ORIGINAL, sizeof ORIGINAL) != 0) {
        write_log("App Recipes Beat Sync 1.0.1: not active. The game code is not 1.0 US, or another mod changed it.");
        return TRUE;
    }
    if (!VirtualProtect(at, sizeof ORIGINAL, PAGE_EXECUTE_READWRITE, &old)) {
        write_log("App Recipes Beat Sync 1.0.1: not active. Error %lu.", GetLastError());
        return TRUE;
    }
    at[0] = 0xE8;
    *(int *)(at + 1) = (int)((unsigned char *)hook - (at + 5));
    memset(at + 5, 0x90, sizeof ORIGINAL - 5);
    VirtualProtect(at, sizeof ORIGINAL, old, &old);
    FlushInstructionCache(GetCurrentProcess(), at, sizeof ORIGINAL);
    write_log("App Recipes Beat Sync 1.0.1: active.");
    return TRUE;
}
