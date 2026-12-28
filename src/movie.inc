/* Z6 movie live view. Source boxes in 720 x 480 OSD pixels; destination
 * anchors in the same 480 x 720 space as the still-photo layout.
 * Take complete groups from this frame, including both channel levels. */
enum { MOVIE=5 };
static const Box movie_fields[]={
    /* Extra top status, quality and time, mechanical and electronic VR. */
    {184,0,274,44,112,113},
    {468,44,720,92,-472,60},
    {0,187,68,226,-461,180},
    {0,226,68,268,-461,225},
    /* Response + wind filter, microphone gain, stereo meters. */
    {0,268,130,309,108,602},
    {0,309,108,349,8,242},
    {0,349,168,394,-472,602},
    {0,394,80,430,8,547},
    /* +/- is separate from the ISO frame. */
    {262,416,395,480,158,654},
    {395,416,432,480,0,654},
    {432,416,592,480,-472,654},
    /* The complete native recording flag and REC move as a single group. */
    {64,0,184,44,8,492}
};
#define NM (sizeof(movie_fields)/sizeof(movie_fields[0]))
/* Five shared header fields are rendered by header(). */
enum { HEADER_FIELDS=5, METERS=6, POWER=7, APERTURE=8, BIAS=9, ISO_BOX=10 };
static const uint8_t shared_fields[] = {0,20,2,3,7,5,8,10,12,14,16,17};

/* A photo RAW badge can look like the right end of the movie timer.
 * Require several independent details outside the still-image badge.
 * Test colour variation without depending on the channel order. */
static PART(".tail") int movie_detail(const Canvas *c,int x,int y,int w,int h){
    unsigned hits=0;
    for(int j=y;j<y+h;j+=3)for(int i=x;i<x+w;i+=3){
        U p=c->src[j*W+i];
        if(present(c,p) && (p&0x00f0f0f0u) && ++hits>=5)return 1;
    }
    return 0;
}
static PART(".tail") int movie_page(const Canvas *c){
    if(!movie_detail(c,603,47,113,39))return 0;
    int format=movie_detail(c,474,47,54,39);
    int audio=movie_detail(c,65,350,68,42) && movie_detail(c,3,310,88,38);
    if(!format && !audio)return 0;
    return movie_detail(c,126,425,128,53) && movie_detail(c,439,424,148,54);
}
/* The +/- glyph and ISO box are neighbours. Prefer a real gap when
 * the active font or stroke extends across the nominal seam. */
static PART(".layout") int iso_seam(const U *src,int top){
    static const int8_t offset[]={0,1,-1,2,-2,3,-3,4,-4,5,-5,6};
    for(unsigned i=0;i<sizeof(offset);i++){
        int x=432+offset[i];
        if(!samples(src,x,top,1,H-top,1))return x;
    }
    return 432;
}
static PART(".tail") int movie_hud(const Canvas *c){
    base_hud(c);
    /* Erase all old rectangles before placing even the first field.
     * A destination can cross several of the former landscape slots. */
    for(unsigned i=0;i<NM+sizeof(shared_fields)+1;i++){
        const Box *b=i<NM?movie_fields+i:
            i==NM?&movie_still:fields+shared_fields[i-NM-1];
        for(int y=b->t;y<b->b;y++)for(int x=b->l;x<b->r;x++)
            c->dst[y*W+x]=c->blank;
    }
    int hist=histogram(c,1);
    if(!header(c,1))return 0;
    Canvas native=*c;native.af=0;
    int aperture_end=158,iso_left=472;
    Box ev={0};
    int seam=iso_seam(c->src,paired(c)?TRACK_END:424);
    for(unsigned i=HEADER_FIELDS;i<sizeof(shared_fields)+NM;i++){
        int id=(int)i-(int)sizeof(shared_fields);
        Box a=id<0?fields[shared_fields[i]]:movie_fields[id];
        if(id<0 && shared_fields[i]==EV_SLOT){if(hist)a.l=676;ev_scale(c,a,0);continue;}
        if(id==BIAS)a.r=seam;
        if(id==ISO_BOX)a.l=seam;
        if(c->af && (id==APERTURE || id==BIAS || (a.t==416 && paired(c))))a.t=TRACK_END;
        if(c->af && id==NM-1)a.b=38;
        const Canvas *paint=id==NM-1?&native:c;
        if(!bounds(paint,&a,0))continue;
        /* Some alpha backdrops fill the entire slot. Use the original
         * bright contour only for these, never shrink the meter bars. */
        if(id!=METERS && (a.b-a.t>=50 || (id>=0 && a.r-a.l==
             movie_fields[id].r-movie_fields[id].l))){
            Box inner=a;
            if(bounds(c,&inner,1))a=inner;
        }
        if(id==METERS && c->af){
            Box peaks=movie_fields[METERS];
            peaks.l=112;
            if(bounds(&native,&peaks,0) && peaks.r>a.r)a.r=peaks.r;
        }
        if(id==POWER){
            if(!battery(c,a))return 0;
            continue;
        }
        if(id==APERTURE)aperture_end=a.x+a.r-a.l;
        if(id==BIAS){ev=a;continue;}
        if(id==ISO_BOX)iso_left=-a.x-(a.r-a.l);
        if(!blit(paint,a,0))return 0;
    }
    if(ev.r>ev.l){
        int w=ev.r-ev.l,h=ev.b-ev.t;
        if(iso_left-aperture_end>=w+6){
            ev.x=aperture_end+(iso_left-aperture_end-w)/2;
            ev.y=654+(h<48?(48-h)/2:0);
        }else{ev.x=247;ev.y=584;}
        if(!blit(c,ev,0))return 0;
    }
    return 1;
}
