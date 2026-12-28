#include "../src/i_nav.h"
int main(void){
    /* Direction keys in landscape coordinates for screen U R D L. */
    const enum BodyKey physical[2][4]={
        {BODY_RIGHT,BODY_DOWN,BODY_LEFT,BODY_UP},
        {BODY_LEFT,BODY_UP,BODY_RIGHT,BODY_DOWN}};
    const unsigned result[12][4]={
        {1,2,5,1},{2,3,6,1},{3,4,7,2},{4,4,8,3},
        {1,6,9,5},{2,7,10,5},{3,8,11,6},{4,8,12,7},
        {5,10,9,9},{6,11,10,9},{7,12,11,10},{8,12,12,11}};
    for(unsigned d=0;d<2;d++)for(unsigned i=0;i<12;i++)for(unsigned k=0;k<4;k++){
        unsigned target=i_target(i+1,d+1,physical[d][k]);
        if(target!=result[i][k])return 1;
        if(target!=i+1 && i_target(target,d+1,physical[d][(k+2)%4])!=i+1)return 2;
    }
    return (i_target(1,0,BODY_UP)||i_target(1,3,BODY_UP)||
            i_target(0,1,BODY_LEFT)||i_target(13,2,BODY_UP)||
            i_target(5,1,(enum BodyKey)4))?3:0;
}
