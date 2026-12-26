/* Optional Grid 0.3.9 reader. No writes to Grid, owner, firmware or card. */
#define GRID_READER
#include <stdint.h>
#include "half.h"
static unsigned saw_half __attribute__((section(".module_data")));
static unsigned grid_state(void){
    if(half_down())saw_half=1;
    uintptr_t p=((uint32_t(*)(void))0x10d327e5)();
    if(!p)return 0;
    if((p&3)||p<0xc0000000u||p>0xcfffffe0u)return 1;
    const volatile uint32_t *owner=(const volatile uint32_t*)p;
    if(owner[0]!=1||owner[4]!=1)return 1;
    __atomic_thread_fence(__ATOMIC_ACQUIRE);
    uintptr_t base=owner[2];
    if((base&63)||base<0xc0000000u||base>0xcfffc000u)return 2;
    const volatile uint32_t *r=(const volatile uint32_t *)(base+0x3ef0);
    if(r[2]!=0x37474450||r[3]!=0x3143525a)return 2;
    unsigned state=__atomic_load_n(r,__ATOMIC_ACQUIRE);
    if(owner[0]!=1||owner[2]!=base||owner[4]!=1||state>99)return 3;
    unsigned held=__atomic_load_n(r+1,__ATOMIC_ACQUIRE);
    if(held>99 || owner[2]!=base || owner[0]!=1 || owner[4]!=1)return 3;
    if(held)return 100+held;
    if(saw_half)return 105;
    return state?state:4;
}
#include "battery.c"
