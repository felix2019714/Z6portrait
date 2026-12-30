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
/* Inclusive inverse of sample(u) = floor((3*u+1)/2). For n<=1441
 * multiplication by 21846 and a shift give exact division by 3. */
static PART(".touch") U touch_edge(U p,U bias){
    return ((2*p+bias)*21846)>>16;
}
static PART(".touch") uint64_t touch_box(U w,U i,U mode){
    U a=READ(w+16),b=READ(w+20);
    if(mode){
        U x,y,r,t;
        if(mode&4){
            x=touch_edge((uint16_t)a,1);
            y=200+touch_edge(a>>16,1);
            r=touch_edge((uint16_t)b,0);
            t=200+touch_edge(b>>16,0);
        }else{
            x=(i&3)*120; y=438+(i>>2)*72;
            r=x+119; t=y+71;
        }
        if(mode&1){a=719-t+(x<<16); b=719-y+(r<<16);}
        else{a=y+((479-r)<<16); b=t+((479-x)<<16);}
    }
    return a|((uint64_t)b<<32);
}
static TOUCH int touch_slot(U w,U i,U mode,int commit){
    if(!ui_ram(w) || (READ(w+4)&65535)!=15 ||
       READ(w+0x84)!=0x1038617d ||
       READ(w+0x80)>1)return 0;
    U prev=mode?mode:touch_mode;
    int pc=prev&8;
    U pad=READ(w+0x78),endpad=READ(w+0x7c);
    if((pad || endpad) && (!pc || pad!=34 || endpad!=0x000a0014))return 0;
    if(pc){
        if(READ(w)-0x8000u>=37 || READ(w+0x48)!=0xc2022870 ||
           (READ(w+0x88)&~0x2000000u)!=0x00890261)return 0;
    }else if(READ(w+0x8c)!=0x103dc189)return 0;
    U a=READ(w+16),b=READ(w+20);
    if(prev&4){
        /* Do not remap retained root widgets underneath a child page. */
        U page=touch_page&255;
        if(!pc && mode && page!=2 && page!=58 && page!=59 && READ(w+0x88)!=0x058302ac)return 0;
        if((uint16_t)b>=720 || (b>>16)>=480 ||
           (uint16_t)a>=(uint16_t)b || (a>>16)>=(b>>16))return 0;
    }else{
        U stock=0x112c3a94+8*i;
        if(a!=READ(stock) || b!=READ(stock+4))return 0;
    }
    uint64_t hit=READ(w+0x70)|((uint64_t)READ(w+0x74)<<32);
    uint64_t stock=pc?0:a|((uint64_t)b<<32);
    /* Native 0x104bf9ba expands both edges after reading +70. Undo
     * exactly its known strip padding without changing those fields. */
    uint64_t mapped=touch_box(w,i,prev)+pad-((uint64_t)endpad<<32);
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
    U prev=mode?mode:touch_mode;
    U slot=prev&8?pc_slot():PALETTE;
    U pool=READ(slot);
    if(!ui_ram(pool) || READ(pool)!=0x008c053c ||
       (uint16_t)READ(pool+4)!=1200)return;
    U list=READ(pool+8);
    if(!ui_ram(list))return;
    U start=list+4800,end=list+5360;
    if(!(prev&4)){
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
/* C3.80 Picture Control event slot. Rotate only the four body keys
 * and their repeats. The original handler retains its normal filtering. */
#define PC_EVENT ((U*)0xc182d7e4)
#define PC_NATIVE 0x1035cb37u
static PART(".layout") U pc_event(U key){
    U mode=__atomic_load_n(&touch_mode,__ATOMIC_ACQUIRE);
    U base=key>=0x38?0x38:2;
    if((mode&8) && key-base<4 && pc_stage()==1 && same_lcd(READ(0xc201e680)) &&
       ((Call)0x101b4dc3)()==(mode&3)){
        U k=key-base;
        key=base+(k^2^(k>>1)^((mode&3)-1));
    }
    return ((U(*)(U))PC_NATIVE)(key);
}
/* Called inside guide_submit's busy guard after the final scene check.
 * On page/rotation changes restore only rectangles still owned by us. */
static TOUCH void touch_bind(U mode,U page){
    U prev=touch_mode;
    if(mode && (!menu_code() || (mode&8?!pc_layout():mode&4?!child_ready(page):
       menu_state()?(__atomic_load_n(&grip,__ATOMIC_ACQUIRE)&3)!=mode:!menu_visible())))mode=0;
    if(mode && page!=page_key())mode=0;
    if(prev && (prev!=mode || page!=touch_page))touch_scan(0);
    touch_page=page;
    touch_token=selector(READ(0xc201e680));
    if(mode)touch_scan(mode);
    __atomic_store_n(&touch_mode,mode,__ATOMIC_RELEASE);
    if((mode|prev)&8)swap_handler(PC_EVENT,PC_NATIVE,(U)pc_event,mode&8);
}
#undef TOUCH
#undef PALETTE
