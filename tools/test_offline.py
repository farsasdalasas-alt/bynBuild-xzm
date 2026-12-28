#!/usr/bin/env python3
"""SIMULATION, not a Godot result. Mirrors pose blending, absorb() and the ground guard of main.gd in Python
on mannequin.glb. No physics, no engine. Planted defects must be rejected. Run from the project root."""
import sys,numpy as np
exec(open('tools/make_character.py').read().replace("if __name__=='__main__': main()",''))
exec(open('tools/glb_lib.py').read())
j,b=load('mannequin.glb');sh=[p for p in prims(j,b) if p['name']=='shoes'][0]
NAT={'walk':1.4,'run':4.8};DT=1/60;ABSORB=.45
corners={s:np.unique(sh['P'][(sh['P'][:,0]>0)==(s=='Left')].round(5),axis=0)-POS[s+'Foot'] for s in ('Left','Right')}
def rx(a): c,s=np.cos(a),np.sin(a);return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def clip(name,t):
    d=CLIPS[name];t=t%d if name!='unarmed_jump' else min(t,d);return frame(name,t,d)
def down(a): return np.array([-np.cos(a),-np.sin(a)])
def absorb(hip,p,z,t,amp,locks,lock_on=True):
    e=np.sin(np.pi/2*t/.12) if t<.12 else .5+.5*np.cos(np.pi*min((t-.12)/(ABSORB-.12),1))
    drop=amp*e;w=np.clip((ABSORB-t)/.15,0,1)
    for s in ('Left','Right'):
        a,k0,f=p[s+'UpLeg'],p[s+'Leg'],p[s+'Foot'];jy=hip-.04
        v=down(a)*L1+down(a+k0)*L2;gy,gz=jy+v[0],v[1];ty,tz=gy,gz
        if gy>ANKLE+.012: locks.pop(s,None)
        else:
            locks.setdefault(s,z+gz);held=locks[s]-z
            if abs(held-gz)>.25: locks[s]=z+gz;held=gz
            if lock_on: tz=gz+(held-gz)*w
        jy-=drop;na,k=ik(ty-jy,tz);p[s+'UpLeg']=na;p[s+'Leg']=k;p[s+'Foot']=a+k0+f-na-k
    return hip-drop
def feet(hip,p):
    out={}
    for s in ('Left','Right'):
        a,k,f=p[s+'UpLeg'],p[s+'Leg'],p[s+'Foot'];v=down(a)*L1+down(a+k)*L2
        ankle=np.array([(.1 if s=='Left' else -.1),hip-.04+v[0],v[1]]);out[s]=ankle+corners[s]@rx(a+k+f).T
    V=np.r_[out['Left'],out['Right']];V[:,1]+=max(-V[:,1].min(),0);return V
def landing(speed,amp,then=None,after=3,lock_on=True,freeze=False,frames=27):
    """touchdown from 'fall'. then = speed the stick asks for after `after` frames."""
    loco=lambda s,cur:'idle' if s<.1 else ('run' if s>(2.3 if cur=='run' else 2.7) else 'walk')
    sp=speed;cur=loco(sp,'fall');ct=0.0;prev=('fall',0.0);blend=.08;bw=0.0;z=0.0;locks={};last=None
    slip=body=0.0;hips=[];low=1e9;n=0
    for i in range(frames):
        if then is not None and i>=after: sp+=np.clip(then-sp,-10*DT,10*DT)
        nx=loco(sp,cur)
        if nx!=cur:
            # as in locomotion(): a walk that starts from standing begins at mid-stance of the left foot
            start=.3*CLIPS['walk'] if cur=='idle' and nx=='walk' else 0.0
            prev=(cur,ct);blend,bw=(.1 if start else .25),0.0;cur,ct=nx,start
        rate=(0.0 if freeze else sp/NAT[cur]) if cur in NAT else 1.0
        hip,p=clip(cur,ct)
        if bw<1:
            h0,p0=clip(*prev);hip=h0+(hip-h0)*bw;p={k:p0[k]+(p[k]-p0[k])*bw for k in p}
        hip=absorb(hip,p,z,i*DT,amp,locks,lock_on);V=feet(hip,p);V[:,2]+=z;hips.append(hip);low=min(low,V[:,1].min())
        if last is not None:
            k=int(np.argmin(V[:,1]))
            if V[k,1]<.03 and last[k,1]<.03: slip+=np.hypot(*(V[k]-last[k])[[0,2]]);body+=sp*DT;n+=1
        last=V;bw=min(bw+DT*max(abs(rate),0)/blend,1.0);ct+=DT*rate;z+=sp*DT
    return dict(slip=slip,body=body,ratio=slip/body if body>0 else 0.0,n=n,min_hip=min(hips),low=low)
bad=0
def report(name,ok,info):
    global bad;bad+=not ok;print('PASS' if ok else 'FAIL',name,info)
# 1) landings that stay still or keep their speed, and a walk started during a standing landing
for name,sp,amp,then in (('stand',0,.16,None),('walk',1.4,.12,None),('run',4.8,.09,None),('stand_then_walk',0,.16,1.4)):
    for after in ((3,8,15) if then else (0,)):
        r=landing(sp,amp,then,after=after);u=landing(sp,amp,then,after=after,lock_on=False);base=landing(sp,0,then,after=after)
        ok=r['slip']<.08 if name.startswith('stand') else r['ratio']<.3
        tag='land_%s%s'%(name,'_after%d'%after if then else '')
        report(tag,ok and r['n']>=4 and r['low']>-.001,'slip %.3f m, body %.3f m, contacts %d | without foot lock %.3f m'%(r['slip'],r['body'],r['n'],u['slip']))
        report('absorb_'+tag[5:],base['min_hip']-r['min_hip']>.04,'hips %.3f m lower than without absorb'%(base['min_hip']-r['min_hip']))
# 2) stick released during a landing: the stop itself still slides; only require that landing adds nothing
for name,sp,amp in (('walk_then_stop',1.4,.12),('run_then_stop',4.8,.09)):
    for after in (0,3,8,15):
        r=landing(sp,amp,0.0,after=after);base=landing(sp,0,0.0,after=after,lock_on=False)
        report('%s_after%d_not_worse'%(name,after),r['slip']<=base['slip']+.01,'slip %.3f m over %.3f m travel (no landing layer: %.3f m)'%(r['slip'],r['body'],base['slip']))
report('mutation_no_foot_lock_caught',landing(1.4,.12,lock_on=False)['slip']>.2,'slip %.3f m'%landing(1.4,.12,lock_on=False)['slip'])
for name,sp,amp in (('walk',1.4,.12),('run',4.8,.09)):
    r=landing(sp,amp,freeze=True);report('mutation_frozen_legs_%s_caught'%name,r['ratio']>=.5,'ratio %.3f'%r['ratio'])
report('mutation_no_absorb_caught',landing(0,0)['min_hip']>.9,'hips stay up')
print('RESULT','PASS' if not bad else 'FAIL');sys.exit(1 if bad else 0)
