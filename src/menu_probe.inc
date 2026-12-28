/* Read-only 4x3 i menu probe. A sampled direction mask is not a key event.
 * No key is consumed, posted or retained. The native highlight is authoritative.
 * Read just the margins to avoid white pictograms and dark selected glyphs. */
static PART(".tail") U menu_slot(const U *s,U origin){
    U found=0;
    for(int i=0;i<12;i++){
        const U *tile=s+(origin+72*(i/6))*W+(i%6)*120;
        int hits=0;
        for(int y=12;y<=60;y+=12){
            for(int x=9;x<=110;x+=101){
                U p=tile[y*W+x];
                U a=p>>24, r=p&255,g=(p>>8)&255,b=(p>>16)&255;
                if(a>=80 && g>=96 && (r>=128 || b>=128))hits++;
            }
        }
        if(hits>=8){
            if(found)return 0;
            found=i+1;
        }
    }
    return found;
}
/* 5x7 opaque white on a dark patch above the original title. */
static PART(".layout") void menu_probe(const Canvas *c,U key,U slot){
    static const uint8_t font[][7]={
        {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},
        {14,17,1,2,4,8,31},{30,1,1,14,1,1,30},
        {2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
        {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},
        {14,17,17,14,17,17,14},{14,17,17,15,1,1,14},
        {17,18,20,24,20,18,17},{15,16,16,14,1,1,30}
    };
    U glyph[6]={10,key/10,key%10,11,slot/10,slot%10};
    for(int y=0;y<29;y++)for(int x=0;x<132;x++){
        U p=0xda000000;
        int dx=x-7,dy=y-4;
        if(dx>=60)dx-=12;
        if(dy>=0 && dy<21 && dx>=0 && dx<108 && !(x>=61 && x<73)){
            int i=dx/18,col=dx%18/3;
            if(col<5 && (font[glyph[i]][dy/3]&(16>>col)))p=0xffffffff;
        }
        c->dst[index_at(c,174+x,326+y)]=p;
    }
}
