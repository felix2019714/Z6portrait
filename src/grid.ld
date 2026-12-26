ENTRY(idle)
SECTIONS {
 .entry 0 : { KEEP(*(.entry)) }
 .init 0x10 : { KEEP(*(.init)) }
 .layout 0x900 : { *(.layout) }
 ASSERT(. <= 0x1d34, "Layout too large")
 .api 0x1f10 : { *(.text*) *(.rodata*) }
 .guide 0x2c5c : { KEEP(*(.guide)) *(.tail) }
 .report 0x3ef0 (NOLOAD) : { KEEP(*(.report)) }
 ASSERT(SIZEOF(.report) == 8, "Report")
 .state 0x3f00 (NOLOAD) : { *(.bss*) }
 .unexpected : { *(.got*) *(.data*) *(.init_array*) }
 ASSERT(SIZEOF(.state) == 8, "Unexpected state")
 ASSERT(SIZEOF(.unexpected) == 0, "Not position-independent")
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.ARM.attributes*) }
}
