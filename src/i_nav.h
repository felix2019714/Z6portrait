/* 4x3 direction mapping. Input is a discrete body key from the UI event thread. */
#ifndef PORTRAIT_I_NAV_H
#define PORTRAIT_I_NAV_H
enum BodyKey { BODY_UP, BODY_RIGHT, BODY_DOWN, BODY_LEFT };
/* 1..12 in existing v0.3.13 order. Zero means do not dispatch.
 * Physical position is defined with the camera held in landscape.
 * At a boundary, remain on the same item until wrap policy is confirmed. */
static inline unsigned i_target(unsigned slot, unsigned grip, enum BodyKey physical){
    if(!slot || slot>12 || (grip!=1 && grip!=2) || (unsigned)physical>3)return 0;
    unsigned key=((unsigned)physical+(grip==1 ? 3 : 1))&3;
    switch(key){
    case BODY_UP:    return slot>4 ? slot-4 : slot;
    case BODY_RIGHT: return slot%4 ? slot+1 : slot;
    case BODY_DOWN:  return slot<=8 ? slot+4 : slot;
    default:         return (slot-1)%4 ? slot-1 : slot;
    }
}
#endif
