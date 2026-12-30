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
/* active_lcd: 0 before first portrait, 1 outside i, 2 after displaying i. */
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
static KEEP void status(U stage,U dir){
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
static U page_depth(void){
    U stack=READ(0xc181f930);
    if(!stack)return 0;
    if((stack&3) || stack<0xc0000000u || stack>0xcffffff4u)return ~0u;
    U depth=READ(stack+8);
    return stack==READ(0xc181f930)?depth:~0u;
}
/* Both i palettes can be drawn by a dedicated shooting overlay without
 * pushing the global MENU stack. Do not dereference a page descriptor. */
static PART(".layout") U palette_layout(void){
    return READ(0xc182e098)?READ(0xc182e0a4):0;
}
#define no_page() (!page_depth())
#define REAR_ROOT 0xc201e6a0u
/* Treat the GUI selector as an opaque frame token, never a pixel address.
 * Every path still needs the exact LCD contract and a quiescent panel. */
static int same_lcd(U token){
    return READ(0xc201e680)==token &&
           READ(0xc201d7a0)==0 && READ(0xc181c778)==1 &&
           READ(0xc1821394)==0xd045f200;
}
static PART(".touch") int stable(void){return same_lcd(REAR_ROOT);}
/* The middle byte is not the page number. Page and item count are
 * separately consumed by the native UI. Ignore unrelated refresh flags. */
static PART(".nav") U page_key(void){return READ(0xc2023884)&~0xff00u;}
#include "menu_nav.inc"
#include "disp.inc"
/* Render when the palette precedes its navigation table. */
static PART(".nav") int menu_visible(void){
    return menu_state() || root_layout();
}
/* A menu can leave the shooting GUI. Only try its grid after a successful
 * portrait frame or a verified native 12-slot state. Known non-LCD channels and malformed selectors pass through. */
static PART(".layout") int menu_candidate(U token){
    if(!__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE) && !menu_visible())return 0;
    if(token==0xc201e768)note(56);
    else if(token==0xc201e830)note(57);
    else if(token && ((token&3) || token-0xc0000000u>=0x10000000u))note(58);
    else return 1;
    return 0;
}
static PART(".layout") void panel_note(void){
    if(!__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE))return;
    note(READ(0xc201d7a0)?51:READ(0xc181c778)!=1?52:
         READ(0xc201e680)!=REAR_ROOT?59:54);
}
/* Only a confirmed root palette may use the 4x3 layout. Values above
 * DETAIL are the source y coordinate of the root grid. */
enum { NATIVE_PAGE=6, EMPTY_CHILD=7, CHILD=8, PICTURE=9, DETAIL=10 };
/* The loader publishes BATDISP's Thumb callback only after a successful
 * load. Resolve each time, never keep a cross-module pointer in Grid. */
typedef U (*PanelCall)(const Canvas*,U,U,U);
static PART(".layout") U panel_call(const Canvas *c,U mode,U page){
    U owner=((Call)0x10d32025)();
    if((owner&3) || owner-0xc0000000u>0xfffffb8u)return 0;
    const U *slot=(const U*)(owner+64);
    U base=__atomic_load_n(slot,__ATOMIC_ACQUIRE)-0x81;
    if((base&63) || base-0xc0000000u>0xfffc000u ||
        READ(base)!=0x33445242 || READ(base+4)!=0x30334d49 ||
        READ(base+8)!=0x50414e31 || READ(owner+64)!=base+0x81)return 0;
    return ((PanelCall)(base+0x101))(c,mode,page,READ(0xc201e680));
}
static PART(".tail") int child_page(void){
    return (READ(0xc20235f4) || READ(0xc2023884)>>16) &&
           (!no_page() || palette_layout()) && !menu_visible();
}
static PART(".layout") int child_ready(U page){
    U count=page>>16,depth=page_depth();
    /* C3.80 has 68 page cases and 50 item slots. Wait for the
     * navigation count to catch up to the new page descriptor. */
    U layout=palette_layout();
    return (page&255)-2u<66 && count-1<50 && count==READ(0xc20235f4) &&
        depth!=~0u && (depth || layout==0xc2021d68 || layout==0xc2020680);
}
/* 0x1035bc88 dispatches by stage before the old i palette has
 * necessarily been retired. Stage 1 is the strip, 2 the editor. */
static PART(".nav") U pc_stage(void){return (READ(0xc182d78c)>>8)&255;}
static PART(".layout") U pc_panel(void){
    U stage=pc_stage();
    if(stage==1)return PICTURE;
    if(stage==2)return DETAIL;
    if(READ(0xc2022a8c)==0xc2022870 && READ(0xc2022aa4)){
        U layout=READ(0xc2022aa8);
        for(U i=0;i<7;i++)if(layout==0xc187f4e0+24*i)return DETAIL;
    }
    return 0;
}
/* First pass may precede the rear LCD mirror (0x10357e9c).
 * Read the active chooser pool then, never cache its widget pointers. */
static PART(".tail") U pc_slot(void){
    if(READ(0xc2022aa4))return 0xc2022aa4;
    return (READ(0xc182d78c)&0xff0000)?0xc182d818:0xc201e698;
}
static PART(".layout") U pc_layout(void){
    U slot=pc_slot(),layout=READ(slot+4);
    return READ(slot-24)==0xc2022870 && READ(slot) &&
           (layout==0xc187ec1c || layout==0xc187ec34 || layout==0xc187ec4c);
}
#include "menu_touch.inc"
#include "hud_touch.inc"
/* Shutter exit can repaint the live HUD before the i cursor, PC stage
 * and LCD mirror are retired. Look below the last grid rule, inside
 * shutter, aperture and ISO, plus the battery/meter at the left.
 * A key bit alone says nothing about which frame has arrived. */
static int live_footer(const U *s){
    for(int x=116;x<=416;x+=150)
        if(!i_detail(s,x,430,144,44))return 0;
    return i_detail(s,0,390,80,90);
}
static PART(".tail") U scene(const Canvas *c,U dir,U token){
    const U *s=c->src;
    /* Both callers validate the selector immediately before classification. */
    int in_menu=__atomic_load_n(&active_lcd,__ATOMIC_RELAXED)==2;
    int root=menu_visible();
    if((in_menu || root) && live_footer(s))goto check_token;
    U panel=in_menu?pc_panel():0;
    if((root || panel) && !i_detail(s,0,280,W,144))return EMPTY_CHILD;
    if(panel==DETAIL)return DETAIL;
    /* A stale grid may still be visible on entry to the active chooser. */
    if(panel){
        U active=READ(0xc1829b20)&255;
        if(active==1 || active==22)return PICTURE;
    }
    if(!panel && child_page()){
        if(!in_menu || !child_ready(page_key()))return NATIVE_PAGE;
        return i_detail(s,0,0,W,H)?CHILD:EMPTY_CHILD;
    }
    if(info_page(s))return INFO;
    int row=grid_page(s,dir,root);
    if(row && root)return row;
    if(in_menu){
        if(panel || pc_layout())return i_detail(s,0,0,W,H)?PICTURE:EMPTY_CHILD;
        U slot=menu_index();
        /* WB opens a separate overlay while the twelve root entries can
         * remain intact. Native selector 0x103e016a maps item 8 to WB 17
         * and page 2 item 5 to WB 18. Item 9 retains the PC fallback.
         * Use the assigned item, never a fixed position in the grid. */
        if(root && slot<12){
            U item=*(volatile const uint16_t *)(0xc2023af8+slot*2);
            U video=(READ(0xc2023884)&255)==2;
            if((item | !video)==(video?5u:9u))return DETAIL;
        }
    }
    /* A nonempty child can arrive before the state switches. Unlike the
     * empty second movie pass, it must not retain the grid key callback. */
    if(row)return NATIVE_PAGE;
check_token:
    if(token!=REAR_ROOT){
        /* Never apply a shooting/Fn layout to a different GUI context. */
        note(token?64:63);
        status(6,dir);
        return 0;
    }
    if(samples(s,0,48,720,64,8)>450){status(7,dir);return 0;}
    if(!root && dial_page(s))return 3;
    int state=*(volatile const int16_t *)0xc24dc3dc;
    if(!no_page()){
        note(60+dir);
        status(half_down()?2:6,dir);return 0;
    }
    /* Grid display preference alone cannot identify a focus frame. */
    int held=half_down();
    if(compact_header(c)){
        U missing=missing_detail(c);
        if(!missing && strokes(c,&fields[12]) && strokes(c,&fields[16]))
            return (movie_page(c) || (strokes(c,&movie_fields[5]) &&
                strokes(c,&movie_fields[6])))?MOVIE:4;
        if(held){
            if(!missing || ((state==0 || state==1) && focus_signature(c)))return 4;
            status(7,missing);return 0;
        }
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
    if(s[16]&~0x200u)return 0;
    for(U i=0;i<16;i++)if(s[i]!=lcd[i])return 0;
    return 1;
}
/* Only the already visible rear movie overlay survives a foreign descriptor. */
static PART(".nav") int movie_bound(void){
    return touch_mode && touch_mode<4 && !(touch_page&1) && selector(READ(0xc201e680))==touch_token && menu_state();
}
static PART(".tail") void input_update(U which,U hud_active,U mode,U page,int drawn){
    if(!which){
        if(!no_page() || palette_layout() || menu_visible() || pc_layout())hud_active=0;
        else if(__atomic_load_n(&active_lcd,__ATOMIC_RELAXED)==2)
            __atomic_store_n(&active_lcd,1,__ATOMIC_RELEASE);
    }
    hud_bind(hud_active);
    menu_bind(mode<4 && (drawn || root_offset || !(page&1))?mode:0);
    touch_bind(mode,page,drawn);
}
PART(".guide") void guide_submit(const U *s,U layer,U output,U sub){
    Image draw=(Image)0x104335c9;
    if(!s || output!=1)goto pass;
    int auxiliary=layer!=1 || sub;
    U addr=__atomic_load_n(&scratch,__ATOMIC_ACQUIRE);
    if(addr<0xc0000000u || addr>0xd0000000u-BYTES || (addr&63))goto pass;
    static const U lcd[16]={ [1]=1,[2]=0xd045f200,[5]=0x01e002d0,[7]=0x02aa0400,[11]=1 };
    if(!matches(s,lcd)){
        if(__atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE))note(41);
        else if(stable() && !no_page())note(40);
        status(4,0);goto pass;
    }
    U token=READ(0xc201e680);
    if(token!=REAR_ROOT && !menu_candidate(token))goto pass;
    if(!same_lcd(token)){
        panel_note();status(5,0);goto pass;
    }
    if(__atomic_exchange_n(&busy,1,__ATOMIC_ACQUIRE))goto pass;
    U mode=0,which=0,page=0,hud_active=0;
    const U *send=s;
    U d[17];
    U dir=((Call)0x101b4dc3)();
    if(dir==1 || dir==2){
        ((void(*)(void))0x104315cb)();
        if(!same_lcd(token) || !matches(s,lcd)){panel_note();status(5,dir);goto done;}
        Box prompt;prompt.r=0;
        Canvas c={(const U *)lcd[2],(U *)addr,dir==1,0,0,&prompt};
        c.blank=backdrop(c.src);
        page=page_key();
        if(auxiliary && !menu_visible() && __atomic_load_n(&active_lcd,__ATOMIC_ACQUIRE)!=2){
            if(!no_page())note(sub?32:31);
            if(!child_page() && info_page(c.src))which=INFO;
        }else which=scene(&c,dir,token);
#ifdef NAV_PROBE
        U key=which>DETAIL?(READ(0xc1f90df8u)>>4)&15:0;
#endif
        /* Native controls can be rebuilt between the visible overlay and
         * an empty pass. Recheck only the same surface, pose and page. */
        if(which==EMPTY_CHILD || (!which && !i_detail(c.src,0,0,W,H))){
            if((touch_mode&3)==dir && touch_token==selector(token) && touch_page==page)
                mode=touch_mode;
            hud_active=hud_dir==dir && token==REAR_ROOT && !which;
            goto done;
        }
        if(which==NATIVE_PAGE)goto done;
        if(!which || (auxiliary && which!=INFO && which<=MOVIE))goto done;
        int shooting=which==1 || which==4 || which==MOVIE;
        if(shooting)c.af=af_border(&c);
        if(c.af)tracking_prompt(&c);
        int ready=which==INFO?info_panel(&c):which==MOVIE?movie_hud(&c):which==1?hud(&c):
                  which==4?focus_hud(&c):which>=CHILD && which<=DETAIL?panel_call(&c,which,page):quick(&c,which);
        if(!ready){status(8,dir);goto done;}
#ifdef NAV_PROBE
        if(which>DETAIL)menu_probe(&c,key,menu_slot(c.src,which));
#endif
        if(c.af){
            af_frame(&c);
            if(prompt.r)draw_prompt(&c);
        }
        ((void(*)(U,U))0x100398b0)(addr,BYTES);
        __asm__ volatile("dsb sy" ::: "memory");
        U now=((Call)0x101b4dc3)();
        if(now!=dir || !same_lcd(token) || !matches(s,lcd)){
            if(which>DETAIL)note(86);
            status(5,now);goto done;
        }
        c.af=0;
        U again=scene(&c,dir,token);
        if(which>=CHILD && page!=page_key())goto done;
        if(again!=which || !same_lcd(token) || !matches(s,lcd)){
            status(5,dir);goto done;
        }
        for(U i=0;i<17;i++)d[i]=s[i];
        d[2]=addr;
        send=d;
        hud_active=shooting;
        if(which==INFO)note(89);
        status(which==4?3:which==MOVIE?10:9,dir);
        if(which>=CHILD)mode=dir|(which==PICTURE?12:which==CHILD?4:which==DETAIL?20:0);
        __atomic_store_n(&active_lcd,which>=CHILD?2:1,__ATOMIC_RELEASE);
    }else{
        if(token!=REAR_ROOT)note(60);else if(!no_page())note(10);
        status(1,dir);
    }
done:
    input_update(which,hud_active?dir:0,mode,page,send==d);
    draw(send);
    __atomic_store_n(&busy,0,__ATOMIC_RELEASE);
    return;
pass:
    if(READ(0xc181c778)!=1 || (output==1 && layer==1 && !sub && !movie_bound())){
        menu_bind(0);
        if(!__atomic_exchange_n(&busy,1,__ATOMIC_ACQUIRE)){
            hud_bind(0);
            touch_bind(0,0,0);
            __atomic_store_n(&busy,0,__ATOMIC_RELEASE);
        }
    }
    draw(s);
}
/* Freestanding AEABI copy used for local Box values. */
KEEP void __aeabi_memcpy(void *to,const void *from,U size){
    volatile uint8_t *d=to;
    const uint8_t *s=from;
    while(size--)*d++=*s++;
}
