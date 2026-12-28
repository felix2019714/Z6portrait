/* Auto-area AF draws the same red stroke through four unrelated HUD
 * regions. Require matching colour evidence from all four corners.
 * Stay off the centre, where subject and individual focus points live.
 * No AF state or point position is written back to the camera. */
static inline U af_index(int n,int x,int y){
    return (n&1?W-1-x:x)+(n&2?H-1-y:y)*W;
}
static PART(".layout") U af_border(const Canvas *c){
    U color=0;
    /* Pick the dominant stroke at top right (away from REC). A single
     * antialiased edge must not choose the colour of the whole frame. */
    for(int n=0;n<4;n++){
        int hits=0;
        for(int y=12;y<138;y+=2)for(int x=12;x<154;x+=2){
            U p=c->src[af_index(n^1,x,y)];
            if(n)hits+=p==color;
            else if((p>>24)>80 && ((p>>8)&255)<100 &&
                    ((p&255)>180 || ((p>>16)&255)>180)){
                if(!hits)color=p;
                hits+=p==color?1:-1;
            }
        }
        if(hits<18)return 0;
    }
    return color;
}
/* Remove untouched fragments only where the original ink was present.
 * Re-form the four corners inside the columns, leaving a clear opening
 * in every side for the native indicators. */
static PART(".layout") void af_frame(const Canvas *c){
    for(int n=0;n<4;n++){
        for(int y=0;y<144;y++)for(int x=0;x<160;x++){
            U k=af_index(n,x,y);
            if(c->dst[k]==c->af && c->src[k]==c->af)c->dst[k]=c->blank;
        }
        for(int y=0;y<49;y++)for(int x=0;x<49;x++){
            if(x>=3 && y>=3)continue;
            int u=n&1?371-x:108+x, v=n&2?579-y:122+y;
            U k=index_at(c,u,v);
            if(!present(c,c->dst[k]))c->dst[k]=c->af;
        }
    }
}
