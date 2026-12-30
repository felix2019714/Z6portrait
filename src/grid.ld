ENTRY(idle)
SECTIONS {
 .entry 0 : { KEEP(*(.entry)) }
 .init 0x10 : { KEEP(*(.init)) }
 .nav 0x20 : { *(.nav) }
 ASSERT(. <= 0x8e4, "Navigation too large")
 /* The loader identity occupies exactly 0x8e4..0x8e7. */
 .layout 0x8e8 : { *(.layout) }
 ASSERT(. <= 0x1eb4, "Layout too large")
 .api 0x1f10 : { *(.text*) *(.rodata*) }
 .guide 0x2c5c : { KEEP(*(.guide)) *(.tail) *(.regions) }
 .itrace 0x3ee8 (NOLOAD) : { KEEP(*(.itrace)) }
 ASSERT(SIZEOF(.itrace) == 4, "Menu note")
 .report 0x3ef0 (NOLOAD) : { KEEP(*(.report)) }
 ASSERT(SIZEOF(.report) == 8, "Report")
 .state 0x3f00 (NOLOAD) : { *(.bss*) }
 .touch 0x3f24 : { *(.touch) }
 ASSERT(. <= 0x4000, "Touch overflow")
 .unexpected : { *(.got*) *(.data*) *(.init_array*) }
 ASSERT(SIZEOF(.state) == 36, "Unexpected state")
 ASSERT(SIZEOF(.unexpected) == 0, "Not position-independent")
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.ARM.attributes*) }
}
