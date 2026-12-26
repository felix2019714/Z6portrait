/* C3.80 live input word 0. Read-only snapshot, no event posting. */
static inline int half_down(void){
    uint32_t v=*(volatile const uint32_t *)(uintptr_t)0xc1f90df8u;
    return (v&0xd0000000u)==0x80000000u;
}
