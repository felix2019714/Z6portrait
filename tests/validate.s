@ Wonder Lantern contributors (c) 2026, Wonder Lantern Community License
@ grid_validate from src/grid/hooks.s. Assembler directives added for host tests.
.syntax unified
.thumb
.text
.global validate
.thumb_func
validate:

// r0 body; ABI/header/CRC checked by loader. No side effects.
movw r1,#20039
movt r1,#17750
ldr.w r2,[r0,#0x8e4]
cmp r1,r2
bne VALIDATE_NO
addw r3,r0,#3764
add.w r3,r3,#4096
ldr r1,[r3]
movw r2,#18759
movt r2,#12632
cmp r1,r2
bne VALIDATE_NO
ldr r1,[r3,#4]
movw r2,#20039
movt r2,#17750
cmp r1,r2
bne VALIDATE_NO
ldr r1,[r3,#8]
cmp r1,#9
bne VALIDATE_NO
ldr r1,[r3,#12]
movw r2,#0x1400
cmp r1,r2
bne VALIDATE_NO
adds r3,#16
movs r0,#9
VALIDATE_LOOP:
ldr r1,[r3],#4
movw r2,#0x1f10
cmp r1,r2
blo VALIDATE_NO
movw r2,#16382
cmp r1,r2
bhi VALIDATE_NO
tst r1,#1
bne VALIDATE_NO
subs r0,#1
bne VALIDATE_LOOP
movs r0,#1
bx lr
VALIDATE_NO:
movs r0,#0
bx lr
