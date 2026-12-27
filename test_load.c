/* Load the built plugin with the original game bytes in memory, and call the
 * patched code. Checks the installation, the registers and the log.
 *
 * i686-w64-mingw32-clang -static -Wl,--image-base=0x400000,--no-dynamicbase -o test_load.exe test_load.c */
#include <windows.h>
#include <stdio.h>
#include <string.h>

/* With the image base 0x400000, this covers the game addresses we use. */
static unsigned char g_space[0x500000];
static int failures;
static void check(const char *what, int good) { printf("%s %s\n", good ? "ok  " : "FAIL", what); failures += !good; }

int main(void)
{
    static const unsigned char code[] = { 0x88,0x5E,0x63, 0x88,0x5E,0x62, 0x88,0x5E,0x45, 0xC3 };
    unsigned char channel[0x100], *at = (unsigned char *)0x4F2520;
    unsigned ebx = 0, esi = (unsigned)channel, moved = 1;
    char text[2000] = "";
    DWORD n = 0;
    DWORD old;
    if ((unsigned)g_space > 0x4F2000 || (unsigned)g_space + sizeof g_space < 0x8AF000 ||
        !VirtualProtect(at, 16, PAGE_EXECUTE_READWRITE, &old)) { puts("the game addresses are not in g_space"); return 2; }
    memcpy(at, code, sizeof code);
    *(int *)0x8AE560 = 180;
    memset(channel, 1, sizeof channel);
    check("the plugin loads", LoadLibraryA("AppRecipes.BeatSync.asi") != NULL);
    check("the game code is patched", at[0] == 0xE8 && at[9] == 0xC3);
    __asm__ volatile("movl %%esp, %%edi\n\tmovl $0x4F2520, %%eax\n\tcall *%%eax\n\tsubl %%esp, %%edi"
                     : "+b"(ebx), "+S"(esi), "=D"(moved) : : "eax", "ecx", "edx", "memory", "cc");
    check("the registers and the stack are kept", ebx == 0 && esi == (unsigned)channel && moved == 0);
    check("the fields are cleared and the others kept", !channel[0x45] && !channel[0x62] && !channel[0x63] && !channel[0x67]
          && channel[0x44] && channel[0x61] && channel[0x64] && channel[0x66] && channel[0x68]);
    HANDLE f = CreateFileA("AppRecipes.BeatSync.log", GENERIC_READ, 3, NULL, OPEN_EXISTING, 0, NULL);
    ReadFile(f, text, sizeof text - 1, &n, NULL);
    CloseHandle(f);
    check("the log has the song and the correction", strstr(text, "active.") && strstr(text, "180") && strstr(text, "corrected"));
    printf("%s%d failures\n", text, failures);
    return failures != 0;
}
