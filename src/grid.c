/* Z6 C3.80, experimental rear LCD module for Wonder Lantern 2026-12-14.
 * See LICENSE and README.md. No firmware edits, GUI setters, card I/O or timers.
 * Host ABI adapted from Wonder Lantern contributors, 2026.
 */
#include <stdint.h>
typedef uint32_t U;
typedef void (*Image)(const U *);
typedef U (*Call)(void);
#define READ(a) (*(volatile const U *)(uintptr_t)(a))
#define KEEP __attribute__((used,noinline))
#define PART(x) __attribute__((section(x),used,noinline))
enum { BYTES=720*480*4 };
static U scratch, busy;
/* Only observe the live input report. Ignore both full release bits. */
#include "half.h"
/* [0] latest status, [1] retained half-press status. Neither stores pointers. */
static U report[2] __attribute__((section(".report"),used));
static PART(".tail") void status(U stage,U dir){
    U code=stage*10+(dir<=3 || (stage==7 && dir<=6)?dir:9);
    __atomic_store_n(&report[0],code,__ATOMIC_RELEASE);
    if(half_down()){
        U last=__atomic_load_n(&report[1],__ATOMIC_RELAXED);
        /* Ordinary transition frames should not erase the compact result. */
        if(stage!=9 || !last || last>=90)
            __atomic_store_n(&report[1],code,__ATOMIC_RELEASE);
    }
}

PART(".entry") U idle(void){return 0;}
PART(".init") U init(void){return 0;}
KEEP U none(void){return 0;}
KEEP U grid_count(U ignored,U axis,U count){return count;}
KEEP U grid_text(U arg,U dst){return ((U(*)(U,U))0x10489f57)(arg,dst);}
KEEP U grid_view(U dev,U desc){return ((U(*)(U,U))0x10243607)(dev,desc);}

/* The card loader retains the allocation for the lifetime of the loaded core.
 * Only the card-ready callback may allocate, at most once per instance. */
KEEP U grid_boot(void){
    U old=0;
    if (!__atomic_compare_exchange_n(&scratch,&old,1,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE))
        return old>1;
    U p=((U(*)(U,U))0x10164a45)(BYTES+63,0);
    if(p<0xc0000000u || p>0xd0000000u-BYTES-63u){
        status(2,0);
        if(p) ((void(*)(U))0x10164a57)(p);
        return 0;
    }
    status(3,0);
    __atomic_store_n(&scratch,(p+63u)&~63u,__ATOMIC_RELEASE);
    return 1;
}

#include "layout.inc"
#include "focus.inc"

/* The current loader does not expose a touch/UI transaction callback.
 * A nonempty stack never enters the shooting layout.
 * Read only the depth, never follow pointers to individual pages. */
static int no_page(void){
    U stack=READ(0xc181f930);
    if(!stack)return 1;
    if((stack&3) || stack<0xc0000000u || stack>0xcffffff4u)return 0;
    return !READ(stack+8) && stack==READ(0xc181f930);
}
static int stable(void){
    return READ(0xc201e680)==0xc201e6a0 &&
           READ(0xc201d7a0)==0 && READ(0xc181c778)==1 &&
           READ(0xc1821394)==0xd045f200;
}
static PART(".tail") U scene(const Canvas *c,U dir){
    const U *s=c->src;
    if(!stable()){status(5,dir);return 0;}
    if(samples(s,0,0,720,80,8)>640){status(7,dir);return 0;}
    if(grid_page(s))return 2;
    if(dial_page(s))return 3;
    int state=*(volatile const int16_t *)0xc24dc3dc;
    if(!no_page()){status(half_down()?2:6,dir);return 0;}
    /* Grid display preference alone cannot identify a focus frame. */
    int held=half_down();
    if(held && compact_header(c)){
        U missing=missing_detail(c);
        if(!missing)return 4;
        /* Keep the existing sparse path available for low-luma strokes. */
        if((state==0 || state==1) && focus_signature(c))return 4;
        status(7,missing);return 0;
    }
    if(state!=0 && state!=1){
        status(6,dir);return 0;
    }
    /* Keep C3.80 state and page protection, use alpha coverage independent
       of the colour of the M glyph, the icons and transformed paint. */
    U top=0,bottom=0,marks=0;
    for(int y=0;y<44;y+=4)for(int x=0;x<720;x+=4){
        U pixel=s[y*W+x];
        if(!present(c,pixel))continue;
        top++;
        if(colored(pixel))marks++;
    }
    for(int y=416;y<480;y+=4)for(int x=0;x<720;x+=4)bottom+=present(c,s[y*W+x]);
    if(bottom<3){status(7,dir);return 0;}
    if(top<3 || (top<32 && marks==top)){
        if(focus_signature(c))return 4;
        status(7,dir);return 0;
    }
    if(state!=0){status(6,dir);return 0;}
    return 1;
}
static int matches(const U *s,const U *lcd){
    if(!s || (s[16]&~0x200u))return 0;
    for(U i=0;i<16;i++)if(s[i]!=lcd[i])return 0;
    return 1;
}
PART(".guide") void guide_submit(const U *s,U layer,U output,U sub){
    Image draw=(Image)0x104335c9;
    if(!s || layer!=1 || output!=1 || sub)goto pass;
    U addr=__atomic_load_n(&scratch,__ATOMIC_ACQUIRE);
    if(addr<0xc0000000u || addr>0xd0000000u-BYTES || (addr&63))goto pass;
    static const U lcd[16]={ [1]=1,[2]=0xd045f200,[5]=0x01e002d0,[7]=0x02aa0400,[11]=1 };
    if(!matches(s,lcd)){status(4,0);goto pass;}
    if(!stable()){status(5,0);goto pass;}
    if(__atomic_exchange_n(&busy,1,__ATOMIC_ACQUIRE))goto pass;
    const U *send=s;
    U d[17];
    U dir=((Call)0x101b4dc3)();
    if(dir==1 || dir==2){
        ((void(*)(void))0x104315cb)();
        if(!stable() || !matches(s,lcd)){status(5,dir);goto done;}
        Canvas c={(const U *)lcd[2],(U *)addr,dir==1,0};
        c.blank=backdrop(c.src);
        U which=scene(&c,dir);
        if(!which)goto done;
        if(!(which==1?hud(&c):which==4?focus_hud(&c):quick(&c,which))){status(8,dir);goto done;}
        ((void(*)(U,U))0x100398b0)(addr,BYTES);
        __asm__ volatile("dsb sy" ::: "memory");
        U now=((Call)0x101b4dc3)();
        if(now!=dir || !stable() || !matches(s,lcd)){status(5,now);goto done;}
        U again=scene(&c,dir);
        if(!again)goto done;
        if(again!=which){status(5,dir);goto done;}
        for(U i=0;i<17;i++)d[i]=s[i];
        d[2]=addr;
        send=d;
        status(which==4?3:9,dir);
    }else status(1,dir);
done:
    draw(send);
    __atomic_store_n(&busy,0,__ATOMIC_RELEASE);
    return;
pass:
    draw(s);
}
/* Freestanding AEABI copy used for local Box values. */
KEEP void __aeabi_memcpy(void *to,const void *from,U size){
    volatile uint8_t *d=to;
    const uint8_t *s=from;
    while(size--)*d++=*s++;
}
