/* Optional Grid 0.3.11 reader. No writes to Grid, owner, firmware or card. */
#define GRID_READER
#include <stdint.h>
#include "half.h"
#ifndef MENU_ONLY
static unsigned saw_half __attribute__((section(".module_data")));
#endif
static unsigned grid_state(void){
#ifndef MENU_ONLY
    if(half_down())saw_half=1;
#endif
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
    const volatile uint32_t *page=(const volatile uint32_t *)(base+0x3ee8);
    unsigned last=page[1]==0x49333131?__atomic_load_n(page,__ATOMIC_ACQUIRE):0;
    if(owner[0]!=1 || owner[2]!=base || owner[4]!=1 || last>99)return 3;
#ifdef MENU_ONLY
    /* Dedicated reader, including for v0.3.11: never substitute a
     * retained shutter sample for the menu result. */
    if(page[1]!=0x49333131)return 2;
    return 200+last;
#else
    if(last>=90)return 200+last;
    if(held)return 100+held;
    if(last && (last<30 || last==40 || last>=60))return 200+last;
    if(saw_half)return 105;
    return state?state:4;
#endif
}
#include "battery.c"
