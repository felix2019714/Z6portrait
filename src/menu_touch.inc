/* Rear i palette. 0x103ffb18 makes 1200 ordinary + 140 interactive
 * slots. 0x103dc1c8 copies the native bounds to +10 and +70, the
 * latter used by both press and release (0x104bf9ba). Never cache
 * pointers across submissions or edit paint, slop, IDs or commands. */
#define PALETTE 0xc182e0acu
#define TOUCH PART(".tail")
static U touch_mode,touch_page,touch_token,root_offset;
static PART(".touch") int ui_ram(U p){
    return !(p&3) && p>=0xc0000000u && p<=0xcfffe000u;
}
/* Only the twelve primary buttons use this fixed transform. */
static PART(".touch") uint64_t touch_box(U i,U mode){
    U x=(i&3)*120, y=438+(i>>2)*72;
    U a=mode&1?648-y+(x<<16):y+((360-x)<<16);
    return a|((uint64_t)(a+71+(119<<16))<<32);
}
static TOUCH int touch_slot(U w,U i,U mode,int commit){
    if(!ui_ram(w) || (READ(w+4)&65535)!=15 ||
       READ(w+0x84)!=0x1038617d ||
       READ(w+0x80)>1)return 0;
    U prev=mode?mode:touch_mode;
    if(READ(w+0x78) || READ(w+0x7c) || READ(w+0x8c)!=0x103dc189)return 0;
    U a=READ(w+16),b=READ(w+20),stock_box=0x112c3a94+8*i;
    if(a!=READ(stock_box) || b!=READ(stock_box+4))return 0;
    uint64_t hit=READ(w+0x70)|((uint64_t)READ(w+0x74)<<32);
    uint64_t stock=a|((uint64_t)b<<32),mapped=touch_box(i,prev);
    if(hit!=stock && hit!=mapped)return 0;
    if(commit){
        uint64_t next=mode?mapped:stock;
        if(next!=hit){
            *(volatile U *)(w+0x70)=(U)next;
            *(volatile U *)(w+0x74)=next>>32;
        }
    }
    return 1;
}
static TOUCH void touch_scan(U mode){
    U slot=PALETTE;
    U pool=READ(slot);
    if(!ui_ram(pool) || READ(pool)!=0x008c053c ||
       (uint16_t)READ(pool+4)!=1200)return;
    U list=READ(pool+8);
    if(!ui_ram(list))return;
    U start=list+4800,end=list+5360;
    {
        /* Locate and validate the complete row-major set before writing. */
        if(mode){
            for(;start+48<=end;start+=4){
                U i=0;
                for(;i<12;i++)if(!touch_slot(READ(start+4*i),i,mode,0))break;
                if(i==12)break;
            }
            if(start+48>end)return;
            root_offset=start-list;
        }else{
            /* A partially rebuilt grid must not prevent restoration of
             * other owned slots. Retain a byte offset, never a pointer. */
            if(!root_offset)return;
            start=list+root_offset;
            root_offset=0;
        }
        end=start+48;
    }
    for(U i=0;start<end;start+=4,i++){
        if(READ(slot)!=pool || READ(pool+8)!=list ||
           (mode && touch_page!=page_key()))return;
        touch_slot(READ(start),i,mode,1);
    }
    if(mode && mode<4 && READ((U)&menu_note)==95)note(90);
}
/* Only update controls after the second page check. Release the old
 * owner before installing another one, including blank-layer refreshes. */
static TOUCH void touch_bind(U mode,U page,U drawn){
    U prev=touch_mode;
    if(mode && (!menu_code() || page!=page_key()))mode=0;
    if(mode && mode<4 && (menu_state()?(__atomic_load_n(&grip,__ATOMIC_ACQUIRE)&3)!=mode:!menu_visible()))mode=0;
    if(mode>=4 && !(mode&24) && !child_ready(page))mode=0;
    if(prev && prev<4 && (prev!=mode || page!=touch_page))touch_scan(0);
    if((mode|prev)>=4)panel_call(0,mode>=4?mode|(drawn<<5):0,page);
    touch_page=page;
    touch_token=selector(READ(0xc201e680));
    if(mode && mode<4)touch_scan(mode);
    __atomic_store_n(&touch_mode,mode,__ATOMIC_RELEASE);
}
#undef TOUCH
#undef PALETTE
