/* Z6 C3.80, experimental rear LCD module for Wonder Lantern 2026-12-14.
 * See LICENSE and README.md. No firmware edits, card I/O or timers.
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
static U scratch, busy, active_lcd;
/* Per-load menu observation, read by the optional battery reader. Keep the
 * most specific observation across menu exit; no pixels or keys recorded. */
static U menu_note __attribute__((section(".itrace"),used));
static KEEP void note(U code){
    U old=__atomic_load_n(&menu_note,__ATOMIC_RELAXED);
    if(code>=old || (old>=90 && code>=90))__atomic_store_n(&menu_note,code,__ATOMIC_RELEASE);
}
/* Only observe the live input report. Ignore both full release bits. */
#include "half.h"
/* [0] latest status, [1] retained half-press status. Neither stores pointers. */
static U report[2] __attribute__((section(".report"),used));
static PART(".tail") void status(U stage,U dir){
    U code=stage==10?93+dir:stage*10+(dir<=3 || (stage==7 && dir<=6)?dir:9);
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
#include "histogram.inc"
#include "focus.inc"
#include "movie.inc"
#include "auto_af.inc"
#ifdef NAV_PROBE
#include "menu_probe.inc"
#endif

/* The current loader does not expose a touch/UI transaction callback.
 * A nonempty stack never enters the shooting layout.
 * Read only the depth, never follow pointers to individual pages. */
static int no_page(void){
    U stack=READ(0xc181f930);
    if(!stack)return 1;
    if((stack&3) || stack<0xc0000000u || stack>0xcffffff4u)return 0;
    return !READ(stack+8) && stack==READ(0xc181f930);
}
#define REAR_ROOT 0xc201e6a0u
/* Treat the GUI selector as an opaque frame token, never a pixel address.
 * Every path still needs the exact LCD contract and a quiescent panel. */
static int same_lcd(U token){
    return READ(0xc201e680)==token &&
           READ(0xc201d7a0)==0 && READ(0xc181c778)==1 &&
           READ(0xc1821394)==0xd045f200;
}
static int stable(void){return same_lcd(REAR_ROOT);}
#include "menu_nav.inc"
#include "disp.inc"
/* A menu can leave the shooting GUI. Only try its grid after a successful
 * portrait frame or a verified native 12-slot state. Known non-LCD channels and malformed selectors pass through. */
static KEEP int menu_candidate(U token){
    if(!__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE) && !menu_state())return 0;
    if(READ(0xc201d7a0) || READ(0xc181c778)!=1)return 0;
    if(READ(0xc1821394)!=0xd045f200){note(59);return 0;}
    if(token==0xc201e768){note(56);return 0;}
    if(token==0xc201e830){note(57);return 0;}
    if(token && ((token&3) || token<0xc0000000u || token>0xcffffffcu)){
        note(58);return 0;
    }
    return 1;
}
/* Diagnose early LCD fallbacks only after a confirmed portrait view.
 * None of these observations authorizes access to an unfamiliar surface. */
static KEEP void panel_note(void){
    if(!__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE))return;
    if(READ(0xc201d7a0))note(51);
    else if(READ(0xc181c778)!=1)note(52);
    else if(READ(0xc201e680)!=0xc201e6a0)note(53);
    else if(READ(0xc1821394)!=0xd045f200)note(54);
    else note(50);
}
static PART(".tail") U scene(const Canvas *c,U dir,U token){
    const U *s=c->src;
    if(!same_lcd(token)){status(5,dir);return 0;}
    if(info_page(s))return INFO;
    int row=grid_page(s,dir);
    if(!row)row=native_grid(s);
    if(row)return row;
    if(token!=REAR_ROOT){
        /* Never apply a shooting/Fn layout to a different GUI context. */
        note(token?64:63);
        status(6,dir);
        return 0;
    }
    if(samples(s,0,48,720,64,8)>450){status(7,dir);return 0;}
    if(dial_page(s))return 3;
    int state=*(volatile const int16_t *)0xc24dc3dc;
    if(!no_page()){
        note(60+dir);
        status(half_down()?2:6,dir);return 0;
    }
    /* Grid display preference alone cannot identify a focus frame. */
    int held=half_down();
    if(compact_header(c) && !missing_detail(c) &&
       strokes(c,fields[12]) && strokes(c,fields[16]))
        return (movie_page(c) || (strokes(c,movie_fields[5]) &&
            strokes(c,movie_fields[6])))?MOVIE:4;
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
    return movie_page(c)?MOVIE:1;
}
static int matches(const U *s,const U *lcd){
    if(!s || (s[16]&~0x200u))return 0;
    for(U i=0;i<16;i++)if(s[i]!=lcd[i])return 0;
    return 1;
}
PART(".guide") void guide_submit(const U *s,U layer,U output,U sub){
    Image draw=(Image)0x104335c9;
    if(!s || output!=1)goto pass;
    int auxiliary=layer!=1 || sub;
    int info_only=auxiliary && !menu_state();
    if(info_only){
        if(__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE) && stable() && !no_page())
            note(sub?32:31);
    }
    U addr=__atomic_load_n(&scratch,__ATOMIC_ACQUIRE);
    if(addr<0xc0000000u || addr>0xd0000000u-BYTES || (addr&63))goto pass;
    static const U lcd[16]={ [1]=1,[2]=0xd045f200,[5]=0x01e002d0,[7]=0x02aa0400,[11]=1 };
    if(!matches(s,lcd)){
        if(__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE))note(41);
        else if(stable() && !no_page())note(40);
        status(4,0);goto pass;
    }
    U token=READ(0xc201e680);
    if((token!=REAR_ROOT && !menu_candidate(token)) || !same_lcd(token)){
        panel_note();status(5,0);goto pass;
    }
    if(__atomic_exchange_n(&busy,1,__ATOMIC_ACQUIRE))goto pass;
    U nav=0,which=0;
    const U *send=s;
    U d[17];
    U dir=((Call)0x101b4dc3)();
    if(dir==1 || dir==2){
        ((void(*)(void))0x104315cb)();
        if(!same_lcd(token) || !matches(s,lcd)){panel_note();status(5,dir);goto done;}
        Box prompt;prompt.r=0;
        Canvas c={(const U *)lcd[2],(U *)addr,dir==1,0,0,&prompt};
        c.blank=backdrop(c.src);
        which=info_only?(info_page(c.src)?INFO:0):scene(&c,dir,token);
#ifdef NAV_PROBE
        U key=which>MOVIE?(READ(0xc1f90df8u)>>4)&15:0;
#endif
        if(!which || (auxiliary && which!=INFO && (which<=MOVIE || !menu_state())))goto done;
        if(which==1 || which==4 || which==MOVIE)c.af=af_border(&c);
        if(c.af)tracking_prompt(&c);
        if(which==INFO)note(88);
        int ready=which==INFO?info_panel(&c):which==MOVIE?movie_hud(&c):which==1?hud(&c):
                  which==4?focus_hud(&c):quick(&c,which);
        if(!ready){if(which>MOVIE)note(80+dir);status(8,dir);goto done;}
#ifdef NAV_PROBE
        if(which>MOVIE)menu_probe(&c,key,menu_slot(c.src,which));
#endif
        if(c.af){
            af_frame(&c);
            if(prompt.r)draw_prompt(&c);
        }
        ((void(*)(U,U))0x100398b0)(addr,BYTES);
        __asm__ volatile("dsb sy" ::: "memory");
        U now=((Call)0x101b4dc3)();
        if(now!=dir || !same_lcd(token) || !matches(s,lcd)){
            if(which>MOVIE)note(now!=dir?85:86);
            else if(now!=dir)note(55);
            else panel_note();
            status(5,now);goto done;
        }
        c.af=0;
        U again=scene(&c,dir,token);
        if(again!=which && which>MOVIE)note(87);
        if(!again || (auxiliary && which!=INFO && !menu_state()))goto done;
        if(again!=which){status(5,dir);goto done;}
        if(!same_lcd(token) || !matches(s,lcd)){
            if(which>MOVIE)note(86);
            status(5,dir);goto done;
        }
        for(U i=0;i<17;i++)d[i]=s[i];
        d[2]=addr;
        send=d;
        if(which==INFO)note(89);
        status(which==4?3:which==MOVIE?10:9,dir);
        if(which>MOVIE){
            nav=dir;
            if(!__atomic_load_n(&grip,__ATOMIC_ACQUIRE))note((token==REAR_ROOT?90:92)+dir);
        }
        if(which!=3)__atomic_store_n(&active_lcd,1,__ATOMIC_RELEASE);
    }else{
        if(token!=REAR_ROOT)note(60);else if(!no_page())note(10);
        status(1,dir);
    }
done:
    if((!auxiliary || nav || !dir || dir>2 || !menu_state()) &&
       (which || !dir || !movie_bound(dir)))menu_bind(nav);
    draw(send);
    __atomic_store_n(&busy,0,__ATOMIC_RELEASE);
    return;
pass:
    if(READ(0xc181c778)!=1 || (output==1 && layer==1 && !sub && !movie_bound(0)))menu_bind(0);
    draw(s);
}
/* Freestanding AEABI copy used for local Box values. */
KEEP void __aeabi_memcpy(void *to,const void *from,U size){
    volatile uint8_t *d=to;
    const uint8_t *s=from;
    while(size--)*d++=*s++;
}
