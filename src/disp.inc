/* DISP pages. The information display shares the native i tile pitch,
 * but has a full parameter panel above the grid. Never bind its keys. */
enum { INFO=2 };
static PART(".nav") int tile_content(const U *s,int y){
    for(int j=0;j<2;j++){
        int count=0;
        for(int x=0;x<720;x+=120)count+=i_detail(s,x+5,y+8+j*72,110,56);
        if(count<3)return 0;
    }
    return 1;
}
static PART(".nav") int info_page(const U *s){
    /* Look across the mode badge on each scanline independently. Dark
     * themes may share a fill with the header, and the background or
     * dividers may come from a different layer. An ordinary i menu has
     * neither the badge nor the three large parameter groups above it. */
    int flat=0,badge=0;
    for(int y=76;y<132;y+=6){
        const U *p=s+W*y;
        if(p[20]!=p[142])continue;
        flat++;
        badge+=p[20]!=p[52] && p[20]!=p[116];
    }
    return flat>=7 && i_detail(s,32,62,106,80) &&
           i_detail(s,160,58,286,88) && i_detail(s,456,58,220,88) &&
           i_detail(s,170,193,290,74) &&
           (badge>=5 || i_columns(s,280)>=3) && tile_content(s,280);
}
static PART(".nav") int info_panel(const Canvas *c){
    /* 1:1 native glyphs. Mode + speed, aperture + count, EV, ISO.
     * Reuse the exact tile layout and original setting prompt. */
    static const Box blocks[]={
        {0,44,456,146,12,58},
        {456,44,720,146,0,165},
        {482,190,698,280,264,171},
        {170,146,650,190,0,275},
        {150,190,480,280,75,334}
    };
    U bg=c->src[70*W+12],dark=c->src[20*W+12];
    for(int y=0;y<720;y++)for(int x=0;x<480;x++)
        c->dst[index_at(c,x,y)]=y>=44 && y<438?bg:dark;
    for(U i=0;i<sizeof(blocks)/sizeof(*blocks);i++){
        Box a=blocks[i];
        if(i==4 && i_detail(c->src,0,190,150,90)){a.l=0;a.x=0;}
        if(!blit(c,a,1))return 0;
    }
    if(!i_detail(c->src,0,0,240,44)){
        if(!blit(c,(Box){240,0,720,44,0,0},1))return 0;
    }else if(!i_caption(c,0,0,44,0))return 0;
    return tiles(c,280) && i_caption(c,264,425,480,662);
}

/* A secondary test for a real 12-item i page. Video may lack contrasting
 * outer rules. The menu state, two rows of icons and hints must agree. */
static PART(".nav") int native_grid(const U *s){
    if(!menu_state())return 0;
    note(77);
    int mid=i_row(s,352);
    if(!mid)mid=i_row(s,334);
    if(!mid)mid=i_row(s,370);
    int y=mid?mid-72:280;
    if(y>=278 && y<=282)y=280;
    if(!i_detail(s,60,y-60,600,56) || !i_detail(s,300,y+148,416,480-y-148))
        return 0;
    note(78);
    if(!tile_content(s,y))return 0;
    note(79);
    if(!mid && i_columns(s,y)<2 && !i_row(s,y))return 0;
    return y;
}
