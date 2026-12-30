/* Based on Wonder Lantern contributors (c) 2026. Modified numerals, percent and outline, see LICENSE. */
#include <stdint.h>

enum { STRIDE = 64, HEIGHT = 32, LEFT = 12, RIGHT = 56, TOP = 9, BOTTOM = 23 };
static uint8_t mask[STRIDE * HEIGHT] __attribute__((aligned(64), section(".module_data")));
static uint32_t busy __attribute__((section(".module_data")));

#ifdef GRID_READER
#include "reader.h"
#else
#include "numerals.h"
#endif

/* Image worker descriptors have signed source and destination endpoints. */
__attribute__((section(".text.entry"),noinline)) static int render_battery(const uint32_t *image)
{
    const int16_t *xy = (const int16_t *)(image + 4);
    if (!image || *(volatile uint8_t *)0xC180AD88 != 2 ||
        image[0] != 1 || image[1] != 7 || image[3] != 0 ||
        xy[0] != 0 || xy[1] != 0 || xy[2] != 60 || xy[3] != 32 ||
        xy[4] != 2 || xy[5] != 396 || xy[6] != 62 || xy[7] != 428 ||
        (image[8] != 0xFF && image[8] != 0xFFFFFFFF) ||
        image[18] != STRIDE || image[19] != HEIGHT ||
        image[2] < 0xC0000000 || image[2] > 0xCFFFF800 || (image[2] & 63))
        return 0;

    union { uint32_t words[14]; uint8_t bytes[56]; } snapshot;
    ((void (*)(void *))0x101FBD87)(&snapshot);
    const unsigned charge = snapshot.words[6];
    if (!snapshot.words[0] || snapshot.bytes[6] != 0 ||
        snapshot.bytes[7] != 0 || snapshot.bytes[8] != 0 ||
        snapshot.bytes[9] != 1 || charge > 100)
        return 0;

    if (__atomic_exchange_n(&busy, 1, __ATOMIC_ACQUIRE))
        return 0;

    const uint8_t *stock = (const uint8_t *)(uintptr_t)image[2];
    for (unsigned row = 0; row < HEIGHT; ++row)
        for (unsigned col = 0; col < STRIDE; ++col)
            mask[row * STRIDE + col] =
                row >= TOP && row < BOTTOM && col >= LEFT && col < RIGHT ?
                0 : stock[row * STRIDE + col];

    /* Leave the original terminal, frame and 64-byte pitch untouched.
       8 x 12 numerals, 10 x 12 percent sign, one-pixel outline in
       the dark pass. No changes to the original paint or transform. */
#ifdef GRID_READER
    unsigned code=grid_state();
    unsigned marker=code>=200?12:code>=100?11:10;
    if(code>=200)code-=100;
    if(code>=100)code-=100;
    unsigned count=2, tens=(code*205u)>>11;
    unsigned label[3]={marker,tens,code-10*tens};
#else
    unsigned count = charge==100 ? 3 : charge>=10 ? 2 : 1;
    unsigned tens=(charge*205u)>>11;
    unsigned label[4]={10,10,10,10};
    if(count==3){label[0]=1; label[1]=0; label[2]=0;}
    else if(count==2){label[0]=tens; label[1]=charge-10*tens;}
    else label[0]=charge;
#endif
    const int outline=image[8]==0xff;
    int x=34-5*(count+1);
    for(unsigned i=0;i<=count;i++,x+=10){
        for(int y=0;y<12;y++)for(int col=0;col<(i==count?10:8);col++){
            uint8_t a=glyph[label[i]][y*10+col];
            if(!a)continue;
            for(int v=-outline;v<=outline;v++)
                for(int u=-outline;u<=outline;u++){
                    uint8_t *p=&mask[(10+y+v)*STRIDE+x+col+u];
                    if(a>*p)*p=a;
                }
        }
    }
    uint32_t copy[22];
    for (unsigned i = 0; i < 22; ++i)
        copy[i] = image[i];
    copy[2] = (uint32_t)(uintptr_t)mask;
    /* Use the original image primitive, color, transform and current target.
       Keep the buffer exclusive until the native graphics queue drains. */
    ((void (*)(const void *))0x10432351)(copy);
    ((void (*)(void))0x10451B2F)();
    __atomic_store_n(&busy, 0, __ATOMIC_RELEASE);
    return 1;
}

__attribute__((section(".battery_draw"),noinline,used)) static void draw(const uint32_t *image)
{
    if (!render_battery(image))
        ((void (*)(const uint32_t *))0x10432351)(image);
}

__attribute__((section(".text.start"))) uintptr_t battery_start(void)
{
    return (uintptr_t)draw;
}

#include "panel.inc"
