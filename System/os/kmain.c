static volatile unsigned short *vga = (volatile unsigned short *)0xB8000;

static void vga_clear(void) {
    for (int i = 0; i < 80 * 25; i++) {
        vga[i] = 0x0F20;
    }
}

static void vga_put(int row, int col, const char *s, unsigned char attr) {
    int c = col;
    while (*s) {
        vga[row * 80 + c] = ((unsigned short)attr << 8) | (unsigned char)*s;
        c++;
        s++;
    }
}

void kmain(void) {
    vga_clear();
    vga_put(0, 0, "PNEUMAOS 0.1", 0x0A);
    vga_put(1, 0, "ring 0", 0x0F);
    vga_put(2, 0, "khazina ready", 0x0F);
    vga_put(3, 0, "oikonomia ready", 0x0F);
    vga_put(4, 0, "daftarfs ready", 0x0F);
    vga_put(5, 0, "agora ready", 0x0F);
    vga_put(7, 0, "boot complete. halt.", 0x0E);
    for (;;) {
        __asm__ volatile("hlt");
    }
}
