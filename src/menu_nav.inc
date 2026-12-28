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

static NAV int menu_state(void){
    U page=READ(0xc2023884);
    return !(READ(0xc182dfa4)&255) && (page&255)<2 && (page>>16)==12 &&
           READ(0xc20235f4)==12 && READ(0xc182e324)<12;
}

/* A subsequent empty primary pass may follow the movie overlay. Only
 * retain an existing registration on that same rear movie menu. Never
 * install a callback based on a skipped submission. */
static NAV int movie_bound(U dir){
    U state=__atomic_load_n(&grip,__ATOMIC_ACQUIRE);
    return state && (!dir || (state&3)==dir) && (state&~3u)!=4 &&
           same_lcd(state&~3u) && !(READ(0xc2023884)&255) && menu_state();
}

static NAV int menu_key(U lr,U key){
    /* Thumb return addresses after BL to the shared dispatcher. */
    switch(key){
    case 0:return lr==0x1038a1a9 || lr==0x1040fe4b;
    case 1:return lr==0x1038a1ff || lr==0x1040fe97;
    case 2:return lr==0x1038a16d || lr==0x1040fe2f;
    case 3:return lr==0x1038a05f || lr==0x1040fd6f;
    default:return 0;
    }
}

static NAV U menu_direction(U key){
    U lr=(U)(uintptr_t)__builtin_return_address(0);
    U state=__atomic_load_n(&grip,__ATOMIC_ACQUIRE), d=state&3;
    if(!d || !menu_key(lr,key))goto stock;
    U token=READ(0xc201e680);
    if(((state&~3u)!=4 && ((state&~3u)!=token || (READ(0xc2023884)&255))) ||
       token==0xc201e768 || token==0xc201e830 || !same_lcd(token) ||
       !menu_state() || ((Call)0x101b4dc3)()!=d)goto changed;
    enum BodyKey physical=key==0?BODY_UP:key==1?BODY_DOWN:key==2?BODY_RIGHT:BODY_LEFT;
    U current=((Call)0x103e0135)(), next=current;
    if(current>=12)goto changed;
    for(U n=0;n<3;n++){
        U dest=i_target(next+1,d,physical);
        if(!dest || dest==next+1)break;
        next=dest-1;
        if(READ(0xc2023a18+8*next))continue;
        if(!same_lcd(token) || !menu_state() || READ(0xc182e324)!=current ||
           __atomic_load_n(&grip,__ATOMIC_ACQUIRE)!=state)goto changed;
        /* Mirror the original direction handler's cursor and call its
         * selection routine once, synchronously on the UI event thread. */
        *(volatile U *)0xc20235f8=next;
        ((void(*)(U))0x103e0a27)(next);
        note(READ(0xc182e324)==next?96:99);
        return 0;
    }
    note(96); /* edge or no selectable neighbour */
    return 0;
changed:
    note(98);
stock:
    return ((U(*)(U))NATIVE)(key);
}

static NAV int menu_build(void){
    return READ(0x1046cc1c)==0x780a49e9 && READ(0x1046cc20)==0xeb011d09 &&
           READ(0x1046cd74)==0x41fce92d && READ(0x1046cd78)==0x46074c93 &&
           READ(0x103e0a28)==0x4cc041fc && READ(0x103e0a2c)==0x26004605 &&
           READ(0xc182dfa8)==0 && READ(0xc182dfb0)==1 &&
           READ(0xc182dfb4)==0x1046cdeb;
}
static NAV void menu_bind(U dir){
    U ours=(U)(uintptr_t)menu_direction;
    U prev=__atomic_load_n(&grip,__ATOMIC_ACQUIRE);
    if(dir && menu_state()){
        if(!menu_build()){note(97);goto release;}
        dir|=(READ(0xc2023884)&255)?4u:READ(0xc201e680);
        if(prev==dir && __atomic_load_n(SLOT,__ATOMIC_ACQUIRE)==ours)return;
        U old=NATIVE;
        __atomic_store_n(&grip,dir,__ATOMIC_RELEASE);
        if(__atomic_compare_exchange_n(SLOT,&old,ours,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE)
           || old==ours){
            if(!prev || prev!=dir || old!=ours)note(95);
            return;
        }
        note(97);
    }
release:
    if(prev || dir){
        __atomic_store_n(&grip,0,__ATOMIC_RELEASE);
        U old=ours;
        if(prev)__atomic_compare_exchange_n(SLOT,&old,NATIVE,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
    }
}
#undef NAV
