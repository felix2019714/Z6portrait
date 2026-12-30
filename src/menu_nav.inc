/* Z6 C3.80, Wonder Lantern CN 2026-12-14. Rear LCD i grid only.
 * The dispatcher tail-calls the active direction handler. Keep all other
 * call sites (including dial events) and all other table entries native.
 * No firmware or instruction writes. Grid remains resident until power-off. */
#include "i_nav.h"
#define NAV PART(".nav")
#define NATIVE 0x1046cd75u
#define SLOT ((U *)(uintptr_t)0xc182dfacu)
/* Selector is zero or word-aligned. Pack its low two bits with the
 * validated grip so a later pass-through cannot retain a different page.
 * 4 is reserved for photo and cannot be an accepted LCD selector. */
static U grip;

/* C3.80 uses the same rear root geometry for pages 1 and 2.
 * Page 2 is also seen during transitions. Require the actual root
 * layout before using the alternate cursor at +8 (0x103e0134). */
static NAV U menu_index(void){
    return READ((READ(0xc2023884)&255)==2?0xc182e328:0xc182e324);
}
static NAV U selector(U token){
    return token==REAR_ROOT && (READ(0xc2023884)&255)==2?0:token;
}
static KEEP int root_layout(void){
    U page=page_key();
    if(page-0xc0000u>2)return 0;
    return READ(0xc182e0a4)==(page==0xc0000?0xc2021ca0:0xc20204f0) &&
           (READ(0xc182e098) || (page==0xc0002 && (READ(0xc182e030)&255)==82));
}
static NAV int menu_state(void){
    U page=page_key();
    return !(READ(0xc182dfa4)&255) && (page-0xc0000u<2 || root_layout()) &&
           READ(0xc20235f4)==12 && menu_index()<12;
}

static NAV int menu_key(U lr,U key){
    /* Thumb return addresses after BL to the shared dispatcher. */
    static const U sites[4][2]={
        {0x1038a1a9,0x1040fe4b},{0x1038a1ff,0x1040fe97},
        {0x1038a16d,0x1040fe2f},{0x1038a05f,0x1040fd6f}};
    return key<4 && (lr==sites[key][0] || lr==sites[key][1]);
}

static NAV U menu_direction(U key){
    U lr=(U)(uintptr_t)__builtin_return_address(0);
    U state=__atomic_load_n(&grip,__ATOMIC_ACQUIRE), d=state&3;
    if(!d || !menu_key(lr,key))goto stock;
    U token=READ(0xc201e680);
    if(((state&~3u)!=4 && ((state&~3u)!=selector(token) || (READ(0xc2023884)&1))) ||
       token==0xc201e768 || token==0xc201e830 || !same_lcd(token) ||
       !menu_state() || ((Call)0x101b4dc3)()!=d)goto changed;
    key^=d-1;
    U current=menu_index(), next=current;
    if(current>=12)goto changed;
    for(U n=0;n<3;n++){
        /* In grip 1 native up/down/right/left become left/right/up/down. */
        U step=key<2?1:4;
        U dest=key&1?next+step:next-step;
        if(dest>=12 || (step==1 && (dest>>2)!=(next>>2)))break;
        next=dest;
        if(READ(0xc2023a18+8*next))continue;
        if(!same_lcd(token) || !menu_state() || menu_index()!=current ||
           __atomic_load_n(&grip,__ATOMIC_ACQUIRE)!=state)goto changed;
        /* Mirror the original direction handler's cursor and call its
         * selection routine once, synchronously on the UI event thread. */
        *(volatile U *)0xc20235f8=next;
        ((void(*)(U))0x103e0a27)(next);
        note(menu_index()==next?96:99);
        return 0;
    }
    note(96); /* edge or no selectable neighbour */
    return 0;
changed:
    note(98);
stock:
    return ((U(*)(U))NATIVE)(key);
}

static NAV int menu_code(void){
    return READ(0x1046cc1c)==0x780a49e9 && READ(0x1046cc20)==0xeb011d09 &&
           READ(0x1046cd74)==0x41fce92d && READ(0x1046cd78)==0x46074c93 &&
           READ(0x103e0a28)==0x4cc041fc && READ(0x103e0a2c)==0x26004605;
}
static NAV int menu_build(void){
    return menu_code() && READ(0xc182dfa8)==0 && READ(0xc182dfb0)==1 &&
           READ(0xc182dfb4)==0x1046cdeb;
}
/* Only replace the matched native handler or our own registration. */
static NAV int swap_handler(U *slot,U stock,U ours,int bind){
    U old=bind?stock:ours;
    return __atomic_compare_exchange_n(slot,&old,bind?ours:stock,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE)
           || old==ours;
}
static NAV void menu_bind(U dir){
    U prev=__atomic_load_n(&grip,__ATOMIC_ACQUIRE);
    if(dir && menu_state()){
        if(menu_build()){
            dir|=(READ(0xc2023884)&1)?4u:selector(READ(0xc201e680));
            __atomic_store_n(&grip,dir,__ATOMIC_RELEASE);
            if(swap_handler(SLOT,NATIVE,(U)menu_direction,1)){
                if(prev!=dir)note(95);
                return;
            }
        }
        note(97);
    }
    __atomic_store_n(&grip,0,__ATOMIC_RELEASE);
    if(prev)swap_handler(SLOT,NATIVE,(U)menu_direction,0);
}
#undef NAV
