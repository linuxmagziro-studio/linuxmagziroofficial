/*
 * magziro-hwprobe — сведения об оборудовании для установщика и скриптов.
 * Только /sys и /proc, без внешних зависимостей. Формат вывода: key=value.
 *
 *   boot=uefi|bios
 *   ram_mib=<число>
 *   disk=<имя> size_gib=<число> rotational=<0|1> removable=<0|1>
 *
 * Использование: magziro-hwprobe [--disks]
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>

static int read_line(const char *path, char *buf, size_t n) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    if (!fgets(buf, (int)n, f)) { fclose(f); return -1; }
    fclose(f);
    buf[strcspn(buf, "\n")] = '\0';
    return 0;
}

static unsigned long long read_ull(const char *path) {
    char b[64];
    if (read_line(path, b, sizeof b) != 0) return 0;
    return strtoull(b, NULL, 10);
}

static void print_boot(void) {
    struct stat st;
    puts(stat("/sys/firmware/efi", &st) == 0 ? "boot=uefi" : "boot=bios");
}

static void print_ram(void) {
    FILE *f = fopen("/proc/meminfo", "r");
    char line[128];
    unsigned long long kib = 0;
    if (!f) return;
    while (fgets(line, sizeof line, f))
        if (sscanf(line, "MemTotal: %llu kB", &kib) == 1) break;
    fclose(f);
    printf("ram_mib=%llu\n", kib / 1024ULL);
}

static void print_disks(void) {
    DIR *d = opendir("/sys/block");
    struct dirent *e;
    if (!d) return;
    while ((e = readdir(d))) {
        char path[512];
        const char *n = e->d_name;
        if (n[0] == '.') continue;
        if (!strncmp(n, "loop", 4) || !strncmp(n, "ram", 3) ||
            !strncmp(n, "zram", 4) || !strncmp(n, "sr", 2) || !strncmp(n, "fd", 2))
            continue;
        snprintf(path, sizeof path, "/sys/block/%s/size", n);
        unsigned long long sectors = read_ull(path);   /* всегда по 512 байт */
        if (sectors == 0) continue;
        snprintf(path, sizeof path, "/sys/block/%s/queue/rotational", n);
        unsigned long long rot = read_ull(path);
        snprintf(path, sizeof path, "/sys/block/%s/removable", n);
        unsigned long long rem = read_ull(path);
        printf("disk=%s size_gib=%llu rotational=%llu removable=%llu\n",
               n, sectors / (2ULL * 1024 * 1024), rot, rem);
    }
    closedir(d);
}

int main(int argc, char **argv) {
    int only_disks = (argc > 1 && !strcmp(argv[1], "--disks"));
    if (!only_disks) { print_boot(); print_ram(); }
    print_disks();
    return 0;
}
