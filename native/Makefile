# Нативные компоненты Linux Magziro: ассемблер, C, C++.
# make            — собрать все утилиты
# make install DESTDIR=... PREFIX=/usr/share/magziro/bin
CC      ?= gcc
CXX     ?= g++
CFLAGS  ?= -O2 -Wall -Wextra -s
CXXFLAGS?= -O2 -std=c++17 -Wall -Wextra -s
BUILD   := build
PREFIX  ?= /usr/local/bin

BINS := $(BUILD)/magziro-cpuid $(BUILD)/magziro-hwprobe $(BUILD)/magziro-sysstat

all: $(BINS)
	@echo "Собрано: $(notdir $(BINS))"

$(BUILD):
	mkdir -p $(BUILD)

# Ассемблер: GNU as + ld, без libc
$(BUILD)/magziro-cpuid: asm/magziro-cpuid.S | $(BUILD)
	as --64 -o $(BUILD)/cpuid.o $<
	ld -s -o $@ $(BUILD)/cpuid.o

$(BUILD)/magziro-hwprobe: c/magziro-hwprobe.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $<

$(BUILD)/magziro-sysstat: cpp/magziro-sysstat.cpp | $(BUILD)
	$(CXX) $(CXXFLAGS) -o $@ $<

install: all
	install -d "$(DESTDIR)$(PREFIX)"
	for b in $(BINS); do install -m755 $$b "$(DESTDIR)$(PREFIX)/"; done

clean:
	rm -rf $(BUILD)

.PHONY: all install clean
