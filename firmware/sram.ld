ENTRY(start)
MEMORY { SRAM (rwx) : ORIGIN = 0x20008000, LENGTH = 32K }
SECTIONS {
 .vectors : { KEEP(*(.vectors)) } > SRAM
 .text : { *(.text*) *(.rodata*) *(.data*) . = ALIGN(4); } > SRAM
 .bss (NOLOAD) : { __zero_start = .; *(.bss*) *(COMMON) . = ALIGN(4); __zero_end = .; } > SRAM
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) }
 ASSERT(__zero_end < 0x2000e000, "No room for stack")
}
