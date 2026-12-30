/* Z6 rear shooting icons, initialized by 0x102f8b26 / 0x102f8c3c.
 * Inclusive native coordinates corresponding to the portrait boxes
 * (8,164)..(87,211) and (412,113)..(471,160).  The ordinary expansion
 * would overlap other controls in portrait. Never change the action,
 * enable flag, paint rectangle, or the underlying focus coordinates. */
static U hud_dir;
typedef struct {U slot,event,callback,origin[3],span;} HudButton;
#define XY(x,y) ((x)+((U)(y)<<16))
static PART(".tail") void hud_bind(U d){
    static const HudButton buttons[]={
        {0xc1827b00,0x048902ac,0x102f8af5,{0,XY(508,8),XY(164,392)},XY(47,79)},
        {0xc1828d90,0x04890236,0x102f8c0d,{0,XY(559,412),XY(113,8)},XY(47,59)}
    };
    if(!d && !hud_dir)return;
    for(U i=0;i<2;i++){
        const HudButton *b=buttons+i;
        U w=READ(b->slot);
        if(!ui_ram(w) || READ(w+0x88)!=b->event || READ(w+0x8c)!=b->callback)continue;
        volatile U *hit=(volatile U *)(w+0x70);
        U old=hit[0];
        if(old){
            if(old!=b->origin[hud_dir] || hit[1]!=old+b->span || hit[2] || hit[3])continue;
        }else if(hit[1] || hit[2]!=40 || hit[3]!=XY(40,40))continue;
        U active=d && READ(w+0x48)==REAR_ROOT && READ(w+0x28) && READ(w+0x80);
        U next=active?b->origin[d]:0;
        if(old==next || READ(b->slot)!=w)continue;
        hit[2]=active?0:40;
        hit[3]=active?0:XY(40,40);
        hit[0]=next;
        hit[1]=active?next+b->span:0;
    }
    hud_dir=d;
}
#undef XY
