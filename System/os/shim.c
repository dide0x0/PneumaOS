typedef void (*NafsSink)(const char *text, unsigned long long length);

extern int nafs_entry(NafsSink sink);
extern void pneuma_console_sink(const char *text, unsigned long long length);

void kmain(void) {
    nafs_entry(pneuma_console_sink);
    for (;;) {
        __asm__ volatile("hlt");
    }
}
