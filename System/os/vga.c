typedef unsigned long long pneuma_u64;

static volatile unsigned short *VGA = (volatile unsigned short *)0xB8000;
static int vga_row = 0;
static int vga_col = 0;
static unsigned char vga_attr = 0x0A;

void vga_set_attr(unsigned char attr) {
    vga_attr = attr;
}

static void vga_scroll_if_needed(void) {
    if (vga_row < 25) return;
    for (int i = 0; i < 80 * 24; i++) {
        VGA[i] = VGA[i + 80];
    }
    for (int i = 0; i < 80; i++) {
        VGA[24 * 80 + i] = ((unsigned short)vga_attr << 8) | ' ';
    }
    vga_row = 24;
}

static void vga_putchar(char c) {
    if (c == '\n') {
        vga_col = 0;
        vga_row++;
        vga_scroll_if_needed();
        return;
    }
    VGA[vga_row * 80 + vga_col] = ((unsigned short)vga_attr << 8) | (unsigned char)c;
    vga_col++;
    if (vga_col >= 80) {
        vga_col = 0;
        vga_row++;
        vga_scroll_if_needed();
    }
}

void pneuma_console_sink(const char *text, pneuma_u64 length) {
    for (pneuma_u64 i = 0; i < length; i++) {
        vga_putchar(text[i]);
    }
}
