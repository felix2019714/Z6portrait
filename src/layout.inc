/* 720x480 photo HUD. Half-open rectangles in original LCD coordinates.
 * Destinations use a 480x720 upright canvas. Signed x: right edge if negative.
 * Native size except 8/7 battery. No invented values or OCR. */
typedef struct {int16_t l,t,r,b,x,y;} Box;
enum {W=720,H=480};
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
 {0,187,64,236,-461,180}, {642,198,720,416,-472,344},
 /* battery, touch, bottom controls */
 {0,390,80,430,8,547}, {0,106,99,187,8,164},
 {115,416,262,480,8,654}, {262,416,395,480,164,654},
 {417,416,589,480,-472,654},
 /* FX is separate from WB. */
 {665,0,720,44,110,113}
};
#define NF (sizeof(fields)/sizeof(fields[0]))
typedef struct {const U *src; U *dst; U cw,blank;} Canvas;
static inline int present(const Canvas *c,U p){
    return (p>>24) && p!=c->blank;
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
static inline U index_at(const Canvas *c,U u,U v){
    return c->cw?u*W+(W-1-v):(H-1-u)*W+v;
}
static inline int ink(U p){
    return (p>>24)>24 && ((p&0xff)>120 || ((p>>8)&255)>120 || ((p>>16)&255)>120);
}
static U samples(const U *s,U x,U y,U nx,U ny,U step){
    U n=0;
    for(U j=0;j<ny;j+=step)for(U i=0;i<nx;i+=step)n+=ink(s[(j+y)*W+x+i]);
    return n;
}
static U bounds(const Canvas *c,Box *a,int bright){
    int l=a->r,r=a->l,t=a->b,b=a->t;
    for(int y=a->t;y<a->b;y++)for(int x=a->l;x<a->r;x++){
        U p=c->src[y*W+x];
        if(bright ? !ink(p) : !present(c,p))continue;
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
static PART(".layout") int blit(const Canvas *c,Box a,int opaque){
    int w=a.r-a.l,h=a.b-a.t;
    int u=a.x<0?-a.x-w:a.x,v=a.y;
    if(u<0||v<0||u+w>480||v+h>720)return 0;
    for(int y=0;y<h;y++){
        U to=index_at(c,u,v+y);
        const U *from=c->src+(a.t+y)*W+a.l;
        for(int x=0;x<w;x++){
            U p=from[x];
            if(opaque||(present(c,p)&&!present(c,c->dst[to])))c->dst[to]=p;
            to+=c->cw?W:-W;
        }
    }
    return 1;
}
/* Keep the count and k together. Tighten only the gap after an isolated
 * opening bracket. Do not alter any numeral or move k across a bracket. */
static int count_gap(const Canvas *c,Box *a,Box *left){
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
static PART(".layout") int header(const Canvas *c){
    static const uint8_t order[]={0,20,1,2,3,7,4};
    Box a[7],left;
    int n=0,width=0,lead=0;
    for(int i=0;i<7;i++){
        Box item=fields[order[i]];
        if(!bounds(c,&item,0))continue;
        /* A shaded counter can fill the complete 64-row slot. The old
         * centring formula then yielded y=-7, rejecting the entire HUD. */
        if(item.b-item.t>50){
            Box contrast=item;
            if(bounds(c,&contrast,1) && contrast.b-contrast.t<=50)item=contrast;
        }
        if(order[i]==4)lead=count_gap(c,&item,&left);
        width+=item.r-item.l+((order[i]==4)?lead:0);
        a[n++]=item;
    }
    for(int k=0;k<3 && width+4*(n-1)>464;k++){
        int fallback=k==0?7:k==1?20:1;
        for(int i=0;i<n;i++){
            if(a[i].l<fields[fallback].l || a[i].l>=fields[fallback].r ||
               a[i].t>=44)continue;
            if(fallback==1){a[i].x=164;a[i].y=60;}
            if(!blit(c,a[i],0))return 0;
            width-=a[i].r-a[i].l;
            for(int j=i+1;j<n;j++)a[j-1]=a[j];
            n--;break;
        }
    }
    if(width+4*(n-1)>464)return 0;
    int gaps=n-1,rem=464-width,gap=0,carry=gaps/2,pos=8;
    if(gaps>0)while(rem>=gaps){rem-=gaps;gap++;}
    for(int i=0;i<n;i++){
        Box item=a[i];
        item.y=25-(item.b-item.t)/2;
        if(item.y<0)item.y=0;
        if(i==n-1 && lead){
            left.x=pos;left.y=item.y;
            if(!blit(c,left,0))return 0;
            pos+=lead;
        }
        item.x=pos;
        if(!blit(c,item,0))return 0;
        pos+=item.r-item.l+gap;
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
static PART(".layout") int battery(const Canvas *c,Box a){
    int w=a.r-a.l,h=a.b-a.t;
    int dw=(8*w+3)/7,dh=(8*h+3)/7;
    if(a.x+dw>480||a.y+dh>602)return 0;
    for(int y=0;y<dh;y++){
        int fy=y?14*y-1:0;
        if(fy>16*(h-1))fy=16*(h-1);
        const U *r=c->src+W*(a.t+(fy>>4))+a.l;
        const U *b=r+((fy>>4)+1<h?W:0);
        U to=index_at(c,a.x,a.y+y);
        for(int x=0;x<dw;x++){
            int fx=x?14*x-1:0;
            if(fx>16*(w-1))fx=16*(w-1);
            int i=fx>>4,j=i+1<w?i+1:i;
            U p=mix16(mix16(r[i],r[j],fx&15),mix16(b[i],b[j],fx&15),fy&15);
            if(present(c,p)&&!present(c,c->dst[to]))c->dst[to]=p;
            to+=c->cw?W:-W;
        }
    }
    return 1;
}
static PART(".layout") int hud(const Canvas *c){
    const U *src=c->src;
    U *out=c->dst;
    for(int k=0;k<W*H;k++)out[k]=src[k];
    for(U i=0;i<NF;i++){
        const Box *f=fields+i;
        for(int y=f->t;y<f->b;y++)for(int x=f->l;x<f->r;x++)
            out[y*W+x]=c->blank;
    }
    if(!header(c))return 0;
    for(U i=5;i<20;i++){
        if(i==7)continue;
        Box a=fields[i];
        if(!bounds(c,&a,0))continue;
        if(i==15){if(!battery(c,a))return 0;continue;}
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
        if(!blit(c,a,0))return 0;
    }
    return 1;
}
static int line(const U *s,U y){
    for(U j=y-5;j<=y+5;j++){
        U n=0;
        for(int x=10;x<720;x+=20)n+=ink(s[j*W+x]);
        if(n>=32)return 1;
    }
    return 0;
}
static int grid_page(const U *s){
    if(samples(s,0,0,720,180,9)>6)return 0;
    if(!line(s,352)||!line(s,280)||!line(s,424))return 0;
    U n=0;
    for(int x=120;x<720;x+=120)for(int i=x-4;i<=x+4;i++){
        U m=0;
        for(int y=290;y<420;y+=8)m+=ink(s[y*W+i]);
        if(m>=14){n++;break;}
    }
    return n>=4 && samples(s,100,220,520,55,4)>8;
}
static int dial_page(const U *s){
    /* Two dial overlays from the supplied photos. Require real title,
       right dial, current option and separate footer groups. */
    if(samples(s,0,0,720,85,6)>4 || samples(s,0,284,720,128,7)>4)return 0;
    if(samples(s,625,155,55,48,3)<8 || samples(s,319,156,83,47,3)<9 ||
       samples(s,246,224,228,52,4)<12)return 0;
    if(samples(s,0,427,62,53,4)<6 || samples(s,425,427,155,53,4)<6 ||
       samples(s,588,427,125,53,4)<4)return 0;
    return 1;
}
static PART(".layout") int centered(const Canvas *c,Box a,int mid,int y,int maxw){
    if(!bounds(c,&a,1))return 1;
    if(a.r-a.l>maxw)return 0;
    a.x=mid-(a.r-a.l)/2;a.y=y;
    return blit(c,a,1);
}
static PART(".layout") int quick(const Canvas *c,int kind){
    /* Keep native alpha of the unoccupied UI surface. Never sample the
     * live sensor image or change the selected index / command mappings. */
    U bg=c->src[60*W+90];
    for(U k=0;k<W*H;k++)c->dst[k]=bg;
    if(kind==2){
        if(!centered(c,(Box){0,212,720,277,0,0},240,378,472))return 0;
        for(int i=0;i<12;i++){
            int x=(i%6)*120,y=i<6?280:352;
            Box a={x,y,x+120,y+72,(i%4)*120,438+(i/4)*72};
            if(!blit(c,a,1))return 0;
        }
        return centered(c,(Box){300,429,720,480,0,0},240,661,472);
    }
    /* Fn1 white balance or Fn2 Picture Control. Keep five slots centred
     * on the live selection. Remove spaces, not pixels. */
    if(!centered(c,(Box){0,214,720,280,0,0},240,379,466))return 0;
    if(!centered(c,(Box){618,92,703,211,0,0},423,105,80))return 0;
    if(!centered(c,(Box){140,145,580,158,0,0},240,286,456))return 0;
    for(int i=0;i<5;i++){
        int x=110+i*100,mid=52+i*94;
        if(!centered(c,(Box){x,158,x+100,211,0,0},mid,301,92))return 0;
        if(!centered(c,(Box){x,92,x+100,145,0,0},mid,235,92))return 0;
    }
    for(U i=0;i<NF;i++)if(i==2||i==4||(i>=17 && i<=19)){
        Box a=fields[i];if(!bounds(c,&a,1))continue;
        if(i==17)a.x=73-(a.r-a.l)/2;
        if(i==18)a.x=223-(a.r-a.l)/2;
        if(i==19)a.x=386-(a.r-a.l)/2;
        if(!blit(c,a,1))return 0;
    }
    return 1;
}
