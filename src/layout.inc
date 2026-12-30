/* 720x480 photo HUD. Half-open rectangles in original LCD coordinates.
 * Destinations use a 480x720 upright canvas. Signed x: right edge if negative.
 * Native size except 8/7 battery. No invented values or OCR. */
typedef struct {int16_t l,t,r,b,x,y;} Box;
/* The EV minus crosses y=416 and the BT badge crosses y=424. Keep both with
 * the scale on every HUD, including full photo and movie. Erasure still
 * covers the old footer (including any continuous dark backdrop). */
enum {W=720,H=480, EV_END=434, EV_SLOT=14};
static const Box fields[]={
 /* Mode, flash, metering, AF area, count. Top positions set by header(). */
 {0,0,112,44,8,7}, {112,0,184,44,125,7},
 {0,430,80,480,197,7}, {346,0,410,44,275,7},
 {589,416,720,480,-472,8},
 /* left and right columns */
 {410,0,490,44,8,60}, {184,0,274,44,-472,60},
 {274,0,346,44,286,60}, {577,0,665,44,8,113},
 {530,44,720,90,-472,602}, {490,0,577,44,8,602},
 {0,289,62,361,8,222}, {640,106,720,187,-472,113},
 {0,187,64,236,-461,180}, {642,198,720,EV_END,-472,344},
 /* battery, touch, bottom controls */
 {0,390,80,430,8,547}, {0,106,99,187,8,164},
 {115,416,262,480,8,654}, {262,416,395,480,164,654},
 {395,416,589,480,-472,654},
 /* FX is separate from WB. */
 {665,0,720,44,110,113}
};
#define NF (sizeof(fields)/sizeof(fields[0]))
typedef struct {const U *src; U *dst; U cw,blank,af; Box *prompt;} Canvas;
static inline int present(const Canvas *c,U p){
    return (p>>24) && p!=c->blank && p!=c->af;
}
static PART(".layout") U backdrop(const U *s){
    /* Only accept a repeated achromatic fill. Do not sample a single AF point. */
    static const uint16_t x[]={115,195,365,511,600};
    static const uint16_t y[]={114,352,105,342,158};
    for(U i=0;i<3;i++){
        U p=s[y[i]*W+x[i]];
        if((p&0xffffffu)!=0)continue;
        U n=0;
        for(U j=i;j<5;j++)n+=p==s[y[j]*W+x[j]];
        if(n>=3)return p;
    }
    return 0;
}
static PART(".layout") U index_at(const Canvas *c,U u,U v){
    return c->cw?u*W+(W-1-v):(H-1-u)*W+v;
}
static inline int ink(U p){
    return (p>>24)>24 && ((p&0xff)>120 || ((p>>8)&255)>120 || ((p>>16)&255)>120);
}
static KEEP U samples(const U *s,U x,U y,U nx,U ny,U step){
    U n=0;
    for(U j=0;j<ny;j+=step)for(U i=0;i<nx;i+=step)n+=ink(s[(j+y)*W+x+i]);
    return n;
}
static U bounds(const Canvas *c,Box *a,int bright){
    int l=a->r,r=a->l,t=a->b,b=a->t;
    for(int y=a->t;y<a->b;y++)for(int x=a->l;x<a->r;x++){
        U p=c->src[y*W+x];
        if(bright ? (p==c->af || !ink(p)) : !present(c,p))continue;
        if(x<l)l=x;
        if(x>=r)r=x+1;
        if(y<t)t=y;
        if(y>=b)b=y+1;
    }
    if(l>=r||t>=b)return 0;
    a->l=l;a->r=r;a->t=t;a->b=b;
    return 1;
}
/* Source rectangles are compile-time bounded. Reject an oversized destination
 * as a whole. Never overwrite a retained central focus point. */
static PART(".layout") int blit(const Canvas *c,const Box *a,int opaque){
    int w=a->r-a->l,h=a->b-a->t;
    int u=a->x<0?-a->x-w:a->x,v=a->y;
    if(u<0||v<0||u+w>480||v+h>720)return 0;
    int peakStart=v==602 && a->t>=349 && a->b<=394?112-a->l:W;
    for(int y=0;y<h;y++){
        U to=index_at(c,u,v+y);
        const U *from=c->src+(a->t+y)*W+a->l;
        for(int x=0;x<w;x++){
            U p=from[x];
            /* In the right end of the meter, red peak bars can share
               the AF colour. The native corner is at the opposite end. */
            int peak=x>=peakStart;
            if(opaque||((present(c,p)||(peak && p && p==c->af))&&!present(c,c->dst[to])))c->dst[to]=p;
            to+=c->cw?W:-W;
        }
    }
    return 1;
}
/* Keep the count and k together. Tighten only the gap after an isolated
 * opening bracket. Do not alter any numeral or move k across a bracket. */
static PART(".nav") int count_gap(const Canvas *c,Box *a,Box *left){
    int end=-1;
    for(int x=a->l;x<a->r;x++){
        U any=0;
        for(int y=a->t;y<a->b;y++)any|=present(c,c->src[y*W+x]);
        if(!any){if(end<0)end=x;continue;}
        if(end<0)continue;
        if(end-a->l<=13 && x-end>6){
            *left=*a;
            left->r=end;
            a->l=x;
            return end-left->l+4;
        }
        break;
    }
    return 0;
}
/* Measure visible bounds, including the compacted bracket, before spacing.
 * Keep the count at the right edge, distribute remainder pixels uniformly.
 * Very wide flags go to their old secondary positions without shrinking. */
static const Box movie_still={592,416,720,480,-472,8};
static PART(".layout") int header(const Canvas *c,int movie){
    static const uint8_t order[]={0,20,1,2,3,7,4};
    Box a[7],left;
    uint8_t source[7];
    int n=0,width=0,lead=0;
    for(int i=0;i<7;i++){
        if(movie && order[i]==1)continue;
        Box *item=&a[n];
        *item=movie && order[i]==4?movie_still:fields[order[i]];
        if(order[i]==4)item->t=EV_END;
        /* Recording dot straddles x=112. Reserve the whole REC group. */
        if(movie && order[i]==0)item->r=64;
        if(!bounds(c,item,0))continue;
        /* A shaded counter can fill the complete 64-row slot. The old
         * centring formula then yielded y=-7, rejecting the entire HUD. */
        if(order[i]==4 || item->b-item->t>50 || (movie && item->b-item->t==44)){
            Box contrast=*item;
            if(bounds(c,&contrast,1) && contrast.b-contrast.t<=50)*item=contrast;
        }
        if(!movie && order[i]==4)lead=count_gap(c,item,&left);
        width+=item->r-item->l+lead;
        source[n++]=order[i];
    }
    int visible=n;
    for(int k=0;k<3 && width+4*(visible-1)>464;k++){
        int fallback=k==0?7:k==1?20:1;
        for(int i=0;i<n;i++){
            if(source[i]!=fallback)continue;
            if(fallback==1){a[i].x=164;a[i].y=60;}
            if(!blit(c,&a[i],0))return 0;
            width-=a[i].r-a[i].l;
            source[i]=255;
            visible--;break;
        }
    }
    if(width+4*(visible-1)>464)return 0;
    int gaps=visible-1,rem=464-width,gap=0,carry=gaps/2,pos=8;
    if(gaps>0)while(rem>=gaps){rem-=gaps;gap++;}
    for(int i=0;i<n;i++){
        if(source[i]==255)continue;
        Box *item=&a[i];
        item->y=25-(item->b-item->t)/2;
        if(item->y<0)item->y=0;
        if(i==n-1 && lead){
            left.x=pos;left.y=item->y;
            if(!blit(c,&left,0))return 0;
            pos+=lead;
        }
        item->x=pos;
        if(!blit(c,item,0))return 0;
        pos+=item->r-item->l+gap;
        carry+=rem;
        if(carry>=gaps){pos++;carry-=gaps;}
    }
    return 1;
}
/* Four 8-bit channels, interpolation in sixteenths. No division helper. */
static inline U mix16(U a,U b,U t){
    const U m=0x00ff00ffu,round=0x00080008u;
    U lo=((a&m)*(16-t)+(b&m)*t+round)>>4;
    U hi=(((a>>8)&m)*(16-t)+((b>>8)&m)*t+round)>>4;
    return (lo&m)|((hi&m)<<8);
}
static PART(".layout") int battery(const Canvas *c,const Box *a){
    int w=a->r-a->l,h=a->b-a->t;
    int dw=(8*w+3)/7,dh=(8*h+3)/7;
    if(a->x+dw>480||a->y+dh>602)return 0;
    for(int y=0;y<dh;y++){
        int fy=y?14*y-1:0;
        if(fy>16*(h-1))fy=16*(h-1);
        const U *r=c->src+W*(a->t+(fy>>4))+a->l;
        const U *b=r+((fy>>4)+1<h?W:0);
        U to=index_at(c,a->x,a->y+y);
        for(int x=0;x<dw;x++){
            int fx=x?14*x-1:0;
            if(fx>16*(w-1))fx=16*(w-1);
            int i=fx>>4,j=i+1<w?i+1:i;
            U p=mix16(mix16(r[i],r[j],fx&15),mix16(b[i],b[j],fx&15),fy&15);
            if(c->af)p=r[i];
            if(present(c,p)&&!present(c,c->dst[to]))c->dst[to]=p;
            to+=c->cw?W:-W;
        }
    }
    return 1;
}
static inline int colored(U p);
static inline int ev_shade(const Canvas *c,U p,int y){
    if(y<416 || (p&0xffffffu))return 0;
    const U *line=c->src+y*W;
    return (p==line[402] && p==line[92]) ||
           (p==line[642] && (p==line[719] || p==line[652]));
}
static KEEP int ev_pixel(const Canvas *c,U p,int y,int compact){
    return present(c,p) && !(compact && colored(p)) && !ev_shade(c,p,y);
}
static PART(".layout") void ev_scale(const Canvas *c,Box *a,int compact){
    /* Shared with half-press. Suppress a flat footer shade while keeping
       the EV strokes. Preserve the native colour of the full overlay. */
    /* BT occupies the space left of the last EV ticks. Keep its tail
       away from the count even if the EV scale is hidden. A histogram
       ends above this area-> Require actual detail across the old seam. */
    Box bt={642,393,676,EV_END,-424,277};
    int linked=samples(c->src,642,424,34,10,2)>=4 && bounds(c,&bt,1);
    if(linked)blit(c,&bt,0);
    int end=0,start=a->b;
    for(int y=a->t;y<a->b;y++)for(int x=a->l;x<a->r;x++){
        U p=c->src[y*W+x];
        if((linked && y>=393 && x<676) || !ev_pixel(c,p,y,compact))continue;
        if(x+1>end)end=x+1;
        if(y<start)start=y;
    }
    if(!end)return;
    for(int y=start;y<a->b;y++)for(int x=a->l;x<end;x++){
        U p=c->src[y*W+x];
        if((linked && y>=393 && x<676) || !ev_pixel(c,p,y,compact))continue;
        U k=index_at(c,472-end+x,a->y+y-start);
        if(!present(c,c->dst[k]))c->dst[k]=p;
    }
}
/* Both native tracking buttons share one baseline just above the
 * shutter strip. Remember one box for this submission only. */
enum { TRACK_SINGLE=316, TRACK_UPPER=176, TRACK_LOWER=528, TRACK_END=426 };
static inline int paired(const Canvas *c){
    return c->prompt->r && c->prompt->y!=TRACK_SINGLE;
}
static PART(".nav") void tracking_prompt(const Canvas *c){
    Box *a=c->prompt;
    if(samples(c->src,300,378,120,45,3)<20)return;
    *a=(Box){294,362,426,TRACK_END,8,TRACK_SINGLE};
    if(samples(c->src,205,378,77,45,3)<12)return;
    /* Measure the upper edge on the OK side. Exit can touch the
       histogram on the right. Both native outlines start on one row. */
    Box left={184,362,350,TRACK_END,0,0};
    if(!bounds(c,&left,1))return;
    a->l=184;a->r=536;a->t=left.t;
    a->y=TRACK_LOWER;
}
static PART(".layout") void erase_box(const Canvas *c,const Box *b){
    for(int y=b->t;y<b->b;y++)for(int x=b->l;x<b->r;x++)
        c->dst[y*W+x]=c->blank;
}
static PART(".layout") void base_hud(const Canvas *c){
    for(int k=0;k<W*H;k++)c->dst[k]=c->src[k];
    Box *a=c->prompt;
    if(!a->r)return;
    erase_box(c,a);
    if(!bounds(c,a,1)){a->r=0;return;}
    if(paired(c)){
        a->x=240-(a->r-a->l)/2;
        if(a->y==TRACK_LOWER)a->y-=a->b-a->t;
    }
}
/* Keep a single hint at its tested left anchor. A pair normally sits
 * below the cursor, inside the lower corners. If a moving target, REC
 * or a histogram uses that row, place both above, beside the touch icon. */
static PART(".nav") void draw_prompt(const Canvas *c){
    Box a=*c->prompt;
    if(paired(c)){
        for(int y=a.y;y<TRACK_LOWER && a.y!=TRACK_UPPER;y++)
            for(int x=a.x-4;x<a.x+a.r-a.l+4;x++){
                if(present(c,c->dst[index_at(c,x,y)])){
                    a.y=TRACK_UPPER;
                    break;
                }
            }
        if(a.y==TRACK_UPPER && a.x<92)a.x=92;
    }
    blit(c,&a,0);
}
static PART(".layout") int hud(const Canvas *c){
    const U *src=c->src;
    base_hud(c);
    for(U i=0;i<NF;i++)erase_box(c,fields+i);
    if(!header(c,0))return 0;
    for(U i=5;i<20;i++){
        if(i==7)continue;
        Box a=fields[i];
        if(i==EV_SLOT){ev_scale(c,&a,0);continue;}
        if(c->af && (i>=18 || (i==17 && paired(c))))a.t=TRACK_END;
        if(!bounds(c,&a,i==19))continue;
        if(i==15){if(!battery(c,&a))return 0;continue;}
        /* Native VR hand has no frame. When the icon is framed only trim
         * a verified enclosing stroke, not the curved shake marks. */
        if(i==13 && a.r-a.l>=28 && a.b-a.t>=22){
            U w=a.r-a.l;
            if(samples(src,a.l,a.t,w,1,1)*4>=3*w &&
               samples(src,a.l,a.b-1,w,1,1)*4>=3*w &&
               samples(src,a.l,a.t+2,w,1,1)*4<3*w){
                a.l+=3;a.r-=3;a.t+=3;a.b-=3;
            }
        }
        if(!blit(c,&a,0))return 0;
    }
    return 1;
}
/* The native i panel uses 6 x 2 tiles, pitch 120 x 72. Its borders can
 * be dimmer than the icons, or expressed in alpha only. Look for a thin
 * line against both neighbouring sides, never an absolute brightness. */
static inline int ridge(const U *p,int step){
    return (*p>>24) && *p!=p[-step] && *p!=p[step];
}
static PART(".layout") int i_row(const U *s,int at){
    int best=0,y0=0,thick=0;
    for(int y=at-9;y<=at+9;y++){
        int score=0;
        for(int x=10;x<W;x+=20)score+=ridge(s+y*W+x,5*W);
        if(score>=20 && ++thick>7)return 0;
        if(score>best){best=score;y0=y;}
    }
    return best>=20?y0:0;
}
static PART(".layout") int i_columns(const U *s,int y){
    int n=0;
    for(int x=120;x<W;x+=120){
        for(int j=x-5;j<=x+5;j++){
            /* A preview can have strong edges at x=120n, but its image
             * and label both stop above the bottom of a real tile. */
            int score=0;
            for(int v=130;v>=10;v-=8){
                if(ridge(s+(y+v)*W+j,6))score++;
                else if(!score)break;
            }
            if(score>=10){n++;break;}
        }
    }
    return n;
}
/* Nonempty tile interiors are independent evidence, including a selected
 * cell whose background is bright and whose icon is dark. */
static PART(".layout") int i_detail(const U *s,int left,int top,int w,int h){
    int changes=0;
    for(int y=top;y<top+h;y+=6){
        const U *p=s+y*W+left;
        for(int x=6;x<w;x+=6)if(p[x]!=p[x-6] && ++changes>=4)return 1;
    }
    return 0;
}
/* A scale or a continuous preview can look like the centre rule.
 * Verify dividers spanning both rows before cutting any tiles. */
static int tile_content(const U *s,int y);
static PART(".layout") int grid_page(const U *s,U dir,int live){
    int mid=i_row(s,352);
    if(!mid && !live)return 0;
    if(!mid)mid=i_row(s,334);
    if(!mid)mid=i_row(s,370);
    int y=mid?mid-72:280;
    if(y>=278 && y<=282)y=280;
    int columns=i_columns(s,y);
    if(columns<3){note(70+dir);return 0;}
    note(74+dir);
    if(!mid && !i_row(s,y) && !i_row(s,y+144))return 0;
    /* Thin video glyphs may fall between samples of the first pass. */
    return tile_content(s,y) || tile_content(s+1,y+2)?y:0;
}
static PART(".tail") int dial_page(const U *s){
    /* Two dial overlays from the supplied photos. Require real title,
       right dial, current option and separate footer groups. */
    static const struct {uint16_t x,y,w; uint8_t h,step,min;} regions[]
        __attribute__((section(".regions")))={
        {0,0,720,85,6,5},{0,284,720,128,7,5},
        {625,155,55,48,3,8},{319,156,83,47,3,9},{246,224,228,52,4,12},
        {0,427,62,53,4,6},{425,427,155,53,4,6},{588,427,125,53,4,4}};
    for(U i=0;i<8;i++){
        U n=samples(s,regions[i].x,regions[i].y,regions[i].w,regions[i].h,regions[i].step);
        if((n>=regions[i].min)==(i<2))return 0;
    }
    return 1;
}
static PART(".layout") int centered(const Canvas *c,Box *a,int mid,int y,int maxw){
    if(!bounds(c,a,1))return 1;
    if(a->r-a->l>maxw)return 0;
    a->x=mid-(a->r-a->l)/2;a->y=y;
    return blit(c,a,1);
}
/* Ignore the uniform fill on each scanline. A full-width shadow must
 * not cancel all 12 cells. Fit unusually long captions to 472 pixels. */
static KEEP int i_caption(const Canvas *c,int left,int t,int b,int v){
    int l=W,r=0,first=b,last=t;
    for(int y=t;y<b;y++){
        const U *p=c->src+y*W;
        int n=0,start=W,end=0;
        for(int x=left;x<W;x++)if(p[x]!=p[0]){
            if(x<start)start=x;
            end=x+1;n++;
        }
        if(!n || n>W-left-8)continue;
        if(start<l)l=start;
        if(end>r)r=end;
        if(y<first)first=y;
        last=y+1;
    }
    if(r<=l)return 1;
    if(v+last-first>720)return 0;
    int width=r-l;
    if(width<=472)return blit(c,&(Box){l,first,r,last,240-width/2,v},1);
    for(int y=first;y<last;y++){
        const U *line=c->src+y*W+l;
        U to=index_at(c,4,v++);
        for(U n=0;n<472;n++){
            c->dst[to]=line[(n*width+236)/472];
            to+=c->cw?W:-W;
        }
    }
    return 1;
}
static PART(".layout") int tiles(const Canvas *c,int kind){
        for(int i=0;i<12;i++){
            int x=(i%6)*120,y=i<6?kind:kind+72;
            Box a={x,y,x+120,y+72,(i%4)*120,438+(i/4)*72};
            if(!blit(c,&a,1))return 0;
        }
    return 1;
}
static PART(".layout") int quick(const Canvas *c,int kind){
    /* Keep native alpha of the unoccupied UI surface. Never sample the
     * live sensor image or change the selected index / command mappings. */
    U bg=kind>3?c->blank:c->src[60*W+90];
    for(U k=0;k<W*H;k++)c->dst[k]=bg;
    if(kind>3){
        /* Preserve native tile pixels/highlight. Title and key hints have
           their own non-overlapping rows. Avoid sampling the grid border
           into the title, which would make its bounds span 720 pixels. */
        if(!i_caption(c,0,kind-62,kind-4,378))return 0;
        if(!tiles(c,kind))return 0;
        return i_caption(c,264,kind<270?418:kind+148,480,658);
    }
    /* Fn1 white balance or Fn2 Picture Control. Keep five slots centred
     * on the live selection. Remove spaces, not pixels. */
    if(!centered(c,&(Box){0,214,720,280,0,0},240,379,466))return 0;
    if(!centered(c,&(Box){618,92,703,211,0,0},423,105,80))return 0;
    if(!centered(c,&(Box){140,145,580,158,0,0},240,286,456))return 0;
    for(int i=0;i<5;i++){
        int x=110+i*100,mid=52+i*94;
        if(!centered(c,&(Box){x,158,x+100,211,0,0},mid,301,92))return 0;
        if(!centered(c,&(Box){x,92,x+100,145,0,0},mid,235,92))return 0;
    }
    for(U i=0;i<NF;i++)if(i==2||i==4||(i>=17 && i<=19)){
        Box a=fields[i];if(!bounds(c,&a,1))continue;
        if(i==17)a.x=73-(a.r-a.l)/2;
        if(i==18)a.x=223-(a.r-a.l)/2;
        if(i==19)a.x=386-(a.r-a.l)/2;
        if(!blit(c,&a,1))return 0;
    }
    return 1;
}
