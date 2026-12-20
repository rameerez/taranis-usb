// SPDX-License-Identifier: GPL-3.0-or-later
#include "calibration.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    Profile p = {.tag={'T','U','C','1'},.centered=11,.dead=20,.margin=16,.jitter=6,.token=1};
    for (unsigned i=0;i<8;i++) p.range[i]=(Range){600,1920,3600};
    assert(valid(&p));
    for(unsigned i=0;i<8;i++) {
        unsigned last=0;
        for(unsigned v=0;v<=4095;v++) {
            unsigned next=mapped(&p,i,v);
            assert(next>=last && next<=4094);
            p.invert=1u<<i;
            assert(mapped(&p,i,v)+next==4094);
            p.invert=0;
            last=next;
        }
        assert(mapped(&p,i,630)==0 && mapped(&p,i,3570)==4094);
        uint16_t held=65535;
        unsigned level=filtered(&p,i,2000,&held);
        assert(level==filtered(&p,i,2004,&held));
        assert(filtered(&p,i,2800,&held)==mapped(&p,i,2800));
    }
    assert(mapped(&p,3,1900)==2047 && mapped(&p,3,1940)==2047);
    assert(mapped(&p,2,1920)!=2047);
    assert(mapped(&p,2,2100)==2047);
    for(unsigned j=0;j<8;j++){
        Profile bad=p;
        bad.range[j]=(Range){1200,1100,3300};
        assert(!valid(&bad));
    }
    p.margin=51;
    assert(!valid(&p));
    puts("PASS: scaling, inversion, edge margin, jitter, centering and profile validation");
}
