/* Z6 C3.80 CN. Paired rear i subpage renderer. Only Grid's verified
 * guide submission calls this entry. Scratch pixels stay owned by Grid.
 * The normal battery callback and battery mask are independent. */
typedef uint32_t U;
typedef U (*KeyFn)(U);
typedef struct {const U *src; U *dst; U cw,blank;} View;
#define RD(a) (*(volatile const U *)(uintptr_t)(a))
#define DATA __attribute__((section(".module_data")))
enum { WIDTH=720, PHEIGHT=480, NORMAL=8, PC=9, EXTRA=10,
       PALETTE=0xc182e0ac, SELECTOR=0xc201e680, ACTIVE=0xc1829b20 };
/* Source units per destination pixel, in twentieths. All dimensions
 * chosen so the last sample is within the given native layer. */
typedef struct {int sx,sy,x,y,w,h,step;} Band;
typedef struct { Band bands[3]; U count,page,mode,token; } Layout;
static Layout current DATA, proposed DATA;
static U armed DATA;

static U page_now(void){return RD(0xc2023884)&~0xff00u;}
static int sample(int n,int step){return (n*step+10)/20;}
static int addr(const View *c,int x,int y){
    return c->cw?x*WIDTH+719-y:(479-x)*WIDTH+y;
}
static void paint(const View *c,const Band *b){
    for(int v=0;v<b->h;v++){
        const U *p=c->src+(b->sy+sample(v,b->step))*WIDTH+b->sx;
        U to=addr(c,b->x,b->y+v);
        for(int u=0;u<b->w;u++){
            c->dst[to]=p[sample(u,b->step)];
            to+=c->cw?WIDTH:-WIDTH;
        }
    }
}
/* Use screen ink rather than assuming that a setting is at a fixed slot.
 * The native highlighted rectangle has a yellow margin in either RGB order. */
static int yellow(U p){
    U r=p&255,g=p>>8&255,b=p>>16&255;
    return p>>24>=64 && g>=105 && ((r>158 && b+50<g)||(b>158 && r+50<g));
}
static int highlight(const View *c,int n){
    int found=-1;
    for(int i=0;i<n;i++){
        int left=360-60*n+120*i,score=0;
        for(int y=350;y<=408;y+=8)
            for(int x=left+10;x<left+116;x+=99)
                score+=yellow(c->src[y*WIDTH+x]);
        if(score>=14){
            if(found>=0)return -1;
            found=i;
        }
    }
    return found;
}
/* Fit native captions including the right-aligned back and OK hints.
 * A wide label uses the full original width. Uniform dimming is not ink. */
static void caption(const View *c,Band *b,int top,int end,int anchor,int below){
    int l=720,r=0;
    for(int y=top;y<end;y++){
        const U *p=c->src+y*WIDTH;
        for(int x=0;x<720;x++){
            U v=p[x];
            if(!(v>>24) || v==p[0] || !(v&0x00ffffffu))continue;
            if(x<l)l=x;
            if(x+1>r)r=x+1;
        }
    }
    int width=r-l,h=end-top;
    b->sy=top;b->x=0;b->w=480;
    if(width>464){
        b->sx=0;b->step=30;b->h=h*2/3;
    }else{
        /* Centre titles, keep the button hints along the bottom right. */
        int zoom=!below && width<=368 && h<=anchor*4/5;
        int crop=zoom?384:480;
        int left=below?720-crop:(l+r-crop)/2;
        if(left>l-6)left=l-6;
        if(left<r+6-crop)left=r+6-crop;
        if(left<0)left=0;
        if(left>720-crop)left=720-crop;
        b->sx=left;b->step=zoom?16:20;b->h=zoom?h*5/4:h;
    }
    b->y=below?anchor:anchor-b->h;
}
static void arrow(const View *c,int right,int y){
    for(int i=-9;i<=9;i++){
        int x=2+(i<0?-i:i);
        for(int j=0;j<3;j++)c->dst[addr(c,right?479-x-j:x+j,y+i)]=0xffeeeeee;
    }
}
/* Native single rows have a 120 px pitch at y=344. Keep all options
 * reachable by letting the camera move the cursor and following it.
 * Multi-row pages retain their actual navigation column count. */
static void render(const View *c,U kind,U page){
    for(U i=0;i<WIDTH*PHEIGHT;i++)c->dst[i]=c->blank;
    Layout *a=&proposed;
    a->page=page;a->count=1;
    Band *row=&a->bands[0];
    *row=(Band){0,0,0,200,480,320,30};
    U nav=RD(0xc182dfa4)&255,id=page&255,n=page>>16;
    int left=0,right=0;
    if(kind==NORMAL){
        if(nav==1 && n>=2 && n<=6){
            int pick=highlight(c,n);
            U cursor=RD(0xc20235f8);
            /* During a split draw only the cursor may be available. Require
             * a known single-row descriptor before trusting it alone. */
            U group=RD(0xc182e030)&255;
            if(pick<0 && cursor<n && ((group==62 && id==33)||(group==63 && id==34)||
               (group==70 && id==44)||(group==71 && id==45)||(group==95 && id==35)||
               (group==94 && id==32)||(group==92 && id==22)))pick=cursor;
            if(pick>=0){
                int first=pick>0?pick-1:0;
                if(first>(int)n-3)first=(int)n-3;
                if(first<0)first=0;
                int sx=n<3?180:360-60*(int)n+120*first;
                *row=(Band){sx,342,15,405,450,95,16};
                left=first>0;right=first+3<(int)n;
                a->count=3;
            }
        }else if(nav==3 && id==5 && n>=10 && n<=15){
            *row=(Band){60,198,0,346,480,176,25};
            a->count=3;
        }else if(nav==9 && (id==6 || id==52 || id==53) && (n==6 || n==8)){
            *row=(Band){120,198,0,320,480,220,20};
            a->count=3;
        }
    }
    if(a->count==3){
        caption(c,&a->bands[1],0,row->sy,row->y,0);
        caption(c,&a->bands[2],418,480,row->y+row->h,1);
    }
    for(U i=0;i<a->count;i++)paint(c,&a->bands[i]);
    if(left)arrow(c,0,452);
    if(right)arrow(c,1,452);
}

/* Invert the exact pixel sampler. The first sample >= edge is also the
 * exclusive end at right+1, so magnified neighbours never share a pixel. */
static int lower(int edge,int size,int step){
    int lo=0,hi=size;
    while(lo<hi){
        int mid=(lo+hi)/2;
        if(sample(mid,step)<edge)lo=mid+1;
        else hi=mid;
    }
    return lo;
}
static uint64_t box(const Layout *a,U p,U q){
    int l=p&65535,t=p>>16,r=q&65535,b=q>>16;
    for(U i=0;i<a->count;i++){
        const Band *k=&a->bands[i];
        int x=k->x+lower(l-k->sx,k->w,k->step);
        int u=k->x+lower(r+1-k->sx,k->w,k->step)-1;
        int y=k->y+lower(t-k->sy,k->h,k->step);
        int v=k->y+lower(b+1-k->sy,k->h,k->step)-1;
        if(x>=u || y>=v)continue;
        if(a->mode&1){p=719-v+(x<<16);q=719-y+(u<<16);}
        else{p=y+((479-u)<<16);q=v+((479-x)<<16);}
        return p|((uint64_t)q<<32);
    }
    /* Empty hits revert to stock bounds in the native hit test. Use a
     * nonempty off-panel rectangle for an option outside the viewport. */
    return 0x0401040104000400ull;
}
static int valid(U p){return !(p&3) && p>=0xc0000000 && p<=0xcfffe000;}
static U pc_slot(void){
    return RD(0xc2022aa4)?0xc2022aa4:(RD(0xc182d78c)&0xff0000)?0xc182d818:0xc201e698;
}
static void scan(const Layout *a,int bind){
    if(!a->mode || (a->mode&16))return;
    int pc=a->mode&8;
    U slot=pc?pc_slot():PALETTE;
    if(pc && bind){
        U style=RD(slot+4);
        if(RD(slot-24)!=0xc2022870 ||
           (style!=0xc187ec1c && style!=0xc187ec34 && style!=0xc187ec4c))return;
    }
    U pool=RD(slot);
    if(!valid(pool) || RD(pool)!=0x008c053c || (uint16_t)RD(pool+4)!=1200)return;
    U list=RD(pool+8);
    if(!valid(list))return;
    for(U i=1200;i<1340;i++){
        if(RD(slot)!=pool || RD(pool+8)!=list || (bind && page_now()!=a->page))return;
        U w=RD(list+4*i);
        if(!valid(w) || (RD(w+4)&65535)!=15 || RD(w+0x84)!=0x1038617d || RD(w+0x80)>1)continue;
        U pad=RD(w+0x78),endpad=RD(w+0x7c);
        if((pad || endpad) && (!pc || pad!=34 || endpad!=0x000a0014))continue;
        if(pc){
            if(RD(w)-0x8000u>=37 || RD(w+0x48)!=0xc2022870 ||
               (RD(w+0x88)&~0x2000000u)!=0x00890261)continue;
        }else{
            U id=a->page&255;
            if(RD(w+0x8c)!=0x103dc189 || (bind && id!=2 && id!=58 && id!=59 &&
                RD(w+0x88)!=0x058302ac))continue;
        }
        U p=RD(w+16),q=RD(w+20);
        if((uint16_t)q>=720 || (q>>16)>=480 ||
           (uint16_t)p>=(uint16_t)q || (p>>16)>=(q>>16))continue;
        uint64_t hit=RD(w+0x70)|((uint64_t)RD(w+0x74)<<32);
        uint64_t stock=pc?0:p|((uint64_t)q<<32);
        uint64_t mapped=box(a,p,q)+pad-((uint64_t)endpad<<32);
        if(hit!=stock && hit!=mapped)continue;
        uint64_t next=bind?mapped:stock;
        if(next!=hit && RD(list+4*i)==w && RD(slot)==pool){
            *(volatile U *)(w+0x70)=(U)next;
            *(volatile U *)(w+0x74)=next>>32;
        }
    }
}

/* Rotate the physical directions at the native object entry, before
 * the camera handles page switches, disabled items and key repeat.
 * Distinct wrappers always have a fixed original tail target. */
static U owner_kind(void){
    switch(RD(ACTIVE)&255){
        case 3:return 1;
        case 14:return 2;
        case 1:case 22:return 3;
        case 9:case 20:return 4;
        default:return 0;
    }
}
static U permitted(U mode,U page){
    U owner=owner_kind(),stage=(RD(0xc182d78c)>>8)&255;
    if(mode&8){
        U slot=pc_slot(),style=RD(slot+4);
        return owner==3 && stage==1 && RD(slot) && RD(slot-24)==0xc2022870 &&
               (style==0xc187ec1c || style==0xc187ec34 || style==0xc187ec4c)?3:0;
    }
    if(owner==4)return (mode&16) || (page&255)==17 || (page&255)==18?4:0;
    if(mode&16)return 0;
    if((owner==1 || owner==2) && (page>>16)==RD(0xc20235f4) &&
       (RD(0xc182dfa4)&255)>0 && (RD(0xc182dfa4)&255)<=16)return owner;
    return 0;
}
static U rotate_key(U key,U owner){
    U state=__atomic_load_n(&armed,__ATOMIC_ACQUIRE);
    U base=key>=0x38?0x38:2;
    if((state>>8)!=owner || key-base>=4)return key;
    U d=state&3,pg=__atomic_load_n(&current.page,__ATOMIC_RELAXED);
    U token=__atomic_load_n(&current.token,__ATOMIC_RELAXED);
    U seen=RD(SELECTOR);
    if((seen!=token && !(pg==0xc0002 && (token==0 || token==0xc201e6a0) &&
       (seen==0 || seen==0xc201e6a0))) || token==0xc201e768 || token==0xc201e830 ||
       RD(0xc201d7a0) || RD(0xc181c778)!=1 || RD(0xc1821394)!=0xd045f200 ||
       page_now()!=pg || permitted(state,pg)!=owner ||
       ((U(*)(void))0x101b4dc3)()!=d || __atomic_load_n(&armed,__ATOMIC_ACQUIRE)!=state)return key;
    U k=key-base;
    return base+(k^2^(k>>1)^(d-1));
}
#define ROUTE(name,num,native) static U name(U k){return ((KeyFn)native)(rotate_key(k,num));}
ROUTE(photo_key,1,0x103897bd)
ROUTE(video_key,2,0x1040fbf9)
ROUTE(picture_key,3,0x1035cb37)
ROUTE(wb_key,4,0x1037cfad)
static void route(U owner,int enable){
    U *slot,native,ours;
    switch(owner){
        case 1:slot=(U*)0xc18299b0;native=0x103897bd;ours=(U)photo_key;break;
        case 2:slot=(U*)0xc182d054;native=0x1040fbf9;ours=(U)video_key;break;
        case 3:slot=(U*)0xc182d7e4;native=0x1035cb37;ours=(U)picture_key;break;
        case 4:slot=(U*)0xc182db60;native=0x1037cfad;ours=(U)wb_key;break;
        default:return;
    }
    U old=enable?native:ours;
    __atomic_compare_exchange_n(slot,&old,enable?ours:native,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
}
/* Repaint of the same window must not briefly expose landscape hits.
 * Still rescan for widgets rebuilt by the camera between submissions. */
static int same_window(void){
    if(current.count!=proposed.count)return 0;
    for(U i=0;i<current.count;i++){
        const Band *a=&current.bands[i],*b=&proposed.bands[i];
        if(a->sx!=b->sx || a->sy!=b->sy || a->x!=b->x || a->y!=b->y ||
           a->w!=b->w || a->h!=b->h || a->step!=b->step)return 0;
    }
    return 1;
}
static void commit(U mode,U page,U token,U painted){

    if(page_now()!=page || RD(SELECTOR)!=token)mode=0;
    if(mode && !painted && (mode!=current.mode || page!=current.page))mode=0;
    if(mode && painted && page!=proposed.page)mode=0;
    U owner=mode?permitted(mode,page):0;
    U old=__atomic_load_n(&armed,__ATOMIC_ACQUIRE);
    if(mode && mode==current.mode && page==current.page && token==current.token &&
       (old>>8)==owner && (!painted || same_window())){
        scan(&current,1);
        if(owner)route(owner,1);
        return;
    }
    __atomic_store_n(&armed,0,__ATOMIC_RELEASE);
    if((old>>8)!=owner)route(old>>8,0);
    if(current.mode && (!mode || painted))scan(&current,0);
    if(mode && painted){
        current.count=proposed.count;
        for(U i=0;i<current.count;i++)current.bands[i]=proposed.bands[i];
    }
    current.mode=mode;
    __atomic_store_n(&current.page,page,__ATOMIC_RELAXED);
    __atomic_store_n(&current.token,token,__ATOMIC_RELAXED);
    if(!mode)return;
    scan(&current,1);
    if(owner){
        __atomic_store_n(&armed,(owner<<8)|mode,__ATOMIC_RELEASE);
        route(owner,1);
    }
}
__attribute__((section(".panel_api"),used,noinline))
U panel_api(const View *c,U action,U page,U token){
    if(c){
        if(action<NORMAL || action>EXTRA || page_now()!=page)return 0;
        render(c,action,page);
        return 1;
    }
    commit(action&31,page,token,action&32);
    return 1;
}
