/* Compact LCD overlay observed during shutter half-press. No input injection,
 * no cached full HUD, no assumptions about the actual buffer count. */
static int has_group(const Canvas *c, unsigned slot){
    const Box *a=fields+slot;
    unsigned hit=0;
    for(int y=a->t;y<a->b;y+=3)
        for(int x=a->l;x<a->r;x+=3)
            if(present(c,c->src[y*W+x]) && ++hit>=8)return 1;
    return 0;
}
static PART(".layout") int focus_signature(const Canvas *c){
    /* Footer contains three separate exposure groups. At least one other
     * shooting indicator must survive. Exclude a simple bar or a blank screen. */
    if(!has_group(c,17)||!has_group(c,18)||!has_group(c,19))return 0;
    if(!has_group(c,2)&&!has_group(c,4)&&!has_group(c,15))return 0;
    unsigned valley=0;
    for(int y=424;y<478;y+=3)
        for(int x=396;x<416;x+=3)valley+=present(c,c->src[y*W+x]);
    return valley<110;
}
/* In the exposure strip keep saturated AF markers at their physical position.
 * Test both channel orders. White / gray EV marks are safe to translate. */
static inline int colored(U p){
    int r=p&255,g=(p>>8)&255,b=(p>>16)&255;
    return r>g+55 || g>r+55 || b>g+55 || g>b+55;
}
/* Count achromatic strokes rather than opaque pixels. A dark status
 * strip can span the gaps, and a red focus point can cross the header. */
static PART(".tail") int strokes(const Canvas *c,Box a){
    U hits=0,space=0;
    for(int y=a.t+1;y<a.b;y+=3)for(int x=a.l+1;x<a.r;x+=3){
        U v=c->src[y*W+x];
        if(present(c,v) && ink(v) && !colored(v))hits++;
        else space++;
        if(hits>=5 && space>=5)return 1;
    }
    return 0;
}
static PART(".tail") int compact_header(const Canvas *c){
    /* Even if some top pixels remain, two separate icon groups indicate
       the normal HUD. Do not use a stored rotation or a previous image. */
    static const uint8_t ids[]={0,7,3,8,20,6,1,5,10};
    U n=0;
    for(U j=0;j<sizeof(ids);j++)
        if(strokes(c,fields[ids[j]]) && ++n>=2)return 0;
    return 1;
}
static PART(".tail") U missing_detail(const Canvas *c){
    for(U j=17;j<=19;j++)if(!strokes(c,fields[j]))return j-14;
    if(strokes(c,fields[2])||strokes(c,fields[4])||strokes(c,fields[15]))return 0;
    return 6;
}
static PART(".layout") void focus_scale(const Canvas *c,Box a){
    int end=0,start=a.b;
    for(int y=a.t;y<a.b;y++)for(int x=a.l;x<a.r;x++){
        U p=c->src[y*W+x];
        if(!present(c,p)||colored(p)||(!(p&0xffffffu) && y>=416 &&
           p==c->src[y*W+402] && p==c->src[y*W+92]))continue;
        if(x+1>end)end=x+1;
        if(y<start)start=y;
    }
    if(!end)return;
    for(int y=start;y<a.b;y++)for(int x=a.l;x<end;x++){
        U p=c->src[y*W+x];
        if(!present(c,p)||colored(p)||(!(p&0xffffffu) && y>=416 &&
           p==c->src[y*W+402] && p==c->src[y*W+92]))continue;
        U k=index_at(c,472-end+x,a.y+y-start);
        if(!present(c,c->dst[k]))c->dst[k]=p;
    }
}
static int focus_hud(const Canvas *c){
    /* Only the observed fields are moved. Leave the AF cluster and all
     * other overlays where the camera originally put them. */
    static const uint8_t active[]={2,4,14,15,17,18,19};
    for(int k=0;k<W*H;k++)c->dst[k]=c->src[k];
    /* Some overlays carry a dark horizontal band through all the gaps.
       Clear only its verified flat fill, leaving AF points intact. */
    for(int y=416;y<H;y++){
        U *row=c->dst+y*W;
        U shade=row[402];
        if((shade&0xffffffu) || !present(c,shade) ||
           row[92]!=shade || row[413]!=shade)continue;
        for(int x=0;x<W;x++)if(row[x]==shade)row[x]=c->blank;
    }
    for(int pass=0;pass<2;pass++){
        for(unsigned j=0;j<sizeof(active);j++){
            unsigned id=active[j];
            Box a=fields[id];
            if(id==2){a.x=8;a.y=8;}
            if(id==4){a.t=424;a.y=8;}
            if(id==14)a.b=424;
            if(!pass){
                for(int y=a.t;y<a.b;y++)for(int x=a.l;x<a.r;x++)
                    if(id!=14 || !colored(c->src[y*W+x]))c->dst[y*W+x]=c->blank;
                continue;
            }
            if(id==14){focus_scale(c,a);continue;}
            Box detail=a;
            if(!bounds(c,&a,0))continue;
            /* A continuous footer shade is not part of the control. */
            if((id>=17 || id==4 || id==2) && a.b-a.t==detail.b-detail.t &&
               bounds(c,&detail,1))a=detail;
            if(id==15){
                if(!battery(c,a))return 0;
                continue;
            }
            if(id==4){
                Box left;
                if(count_gap(c,&a,&left)){
                    left.x=a.x+(a.r-a.l)+4;
                    if(!blit(c,left,0))return 0;
                }
            }
            if(!blit(c,a,0))return 0;
        }
    }
    return 1;
}
