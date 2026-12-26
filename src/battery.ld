ENTRY(battery_start)
SECTIONS {
 .module 0x40 : { KEEP(*(.text.start)) *(.text.entry) *(.text*) *(.rodata*) *(.module_data*) }
 .unexpected : { *(.got*) *(.data*) *(.bss*) *(.init_array*) }
 ASSERT(SIZEOF(.unexpected) == 0, "Unexpected section")
 ASSERT(SIZEOF(.module) <= 0x3fc0, "Module too large")
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.ARM.attributes*) }
}
