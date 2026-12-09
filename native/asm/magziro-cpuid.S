# magziro-cpuid — вендор и название CPU через инструкцию CPUID.
# Чистый x86_64 ассемблер (GNU as, синтаксис Intel), без libc, только syscalls Linux.
# Вывод: "vendor=<GenuineIntel|AuthenticAMD|...>" и "brand=<строка>".
# Пишется в журнал magziro-firstboot (/var/log/magziro-firstboot.log).
    .intel_syntax noprefix
    .globl _start

    .section .bss
    .lcomm  vendor, 13
    .lcomm  brand,  49

    .section .rodata
lbl_vendor: .ascii "vendor="
lbl_vendor_end:
lbl_brand:  .ascii "\nbrand="
lbl_brand_end:
newline:    .ascii "\n"

    .text
_start:
    # --- вендор: CPUID(0) -> EBX, EDX, ECX ---
    xor     eax, eax
    cpuid
    mov     dword ptr [vendor],     ebx
    mov     dword ptr [vendor + 4], edx
    mov     dword ptr [vendor + 8], ecx
    mov     r8d, eax                    # максимальный базовый лист

    # --- brand string: листы 0x80000002..4, если поддерживаются ---
    mov     eax, 0x80000000
    cpuid
    cmp     eax, 0x80000004
    jb      .no_brand
    lea     rdi, [brand]
    mov     eax, 0x80000002
    cpuid
    mov     dword ptr [rdi],      eax
    mov     dword ptr [rdi + 4],  ebx
    mov     dword ptr [rdi + 8],  ecx
    mov     dword ptr [rdi + 12], edx
    mov     eax, 0x80000003
    cpuid
    mov     dword ptr [rdi + 16], eax
    mov     dword ptr [rdi + 20], ebx
    mov     dword ptr [rdi + 24], ecx
    mov     dword ptr [rdi + 28], edx
    mov     eax, 0x80000004
    cpuid
    mov     dword ptr [rdi + 32], eax
    mov     dword ptr [rdi + 36], ebx
    mov     dword ptr [rdi + 40], ecx
    mov     dword ptr [rdi + 44], edx
.no_brand:

    # --- вывод ---
    lea     rsi, [lbl_vendor]
    mov     edx, lbl_vendor_end - lbl_vendor
    call    write_out
    lea     rsi, [vendor]
    mov     edx, 12
    call    write_out
    lea     rsi, [lbl_brand]
    mov     edx, lbl_brand_end - lbl_brand
    call    write_out

    # длина brand (до нулевого байта, максимум 48), пропуск ведущих пробелов
    lea     rsi, [brand]
.skip_sp:
    cmp     byte ptr [rsi], ' '
    jne     .len
    inc     rsi
    jmp     .skip_sp
.len:
    xor     edx, edx
.len_loop:
    cmp     edx, 48
    jae     .len_done
    cmp     byte ptr [rsi + rdx], 0
    je      .len_done
    inc     edx
    jmp     .len_loop
.len_done:
    call    write_out
    lea     rsi, [newline]
    mov     edx, 1
    call    write_out

    mov     eax, 60                     # sys_exit
    xor     edi, edi
    syscall

# write_out: rsi = буфер, edx = длина; пишет в stdout (fd 1)
write_out:
    test    edx, edx
    jz      1f
    mov     eax, 1                      # sys_write
    mov     edi, 1
    syscall
1:  ret

    .section .note.GNU-stack,"",@progbits
