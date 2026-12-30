/* Move a dense native histogram only if the graph is on this same
 * LCD overlay. Do not infer a distribution from the viewfinder image.
 * Restrict to the lower-right area between the level and the EV marks. */
static PART(".layout") int histogram(const Canvas *c,int movie){
    int n=0;
    for(int y=290;y<354;y+=10)
        for(int x=490;x<666;x+=10)
            n+=present(c,c->src[y*W+x]);
    if(n<104)return 0;
    Box a={466,246,676,393,movie?-424:-472,0};
    /* Expanded tracking hints own their bottom strip. Keep the graph
       below their upright position and never pick up Exit as graph ink. */
    if(paired(c)){
        if(a.b>c->prompt->t)a.b=c->prompt->t;
        c->prompt->y=TRACK_UPPER;
    }
    if(!bounds(c,&a,0) || a.r-a.l<166 || a.b-a.t<76)return 0;
    a.y=(movie?594:646)-(a.b-a.t);
    for(int y=a.t;y<a.b;y++)for(int x=a.l;x<a.r;x++)
        c->dst[y*W+x]=c->blank;
    return blit(c,&a,0);
}
