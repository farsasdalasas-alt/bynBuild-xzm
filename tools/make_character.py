#!/usr/bin/env python3
"""Builds mannequin.glb (mesh, skeleton, flat-colour materials, animations) from the numbers below.
Original work: no imported mesh, texture, motion capture or third-party asset. Needs numpy only.
Run from the project root; the output is byte-for-byte reproducible with the same numpy version."""
import json,struct,numpy as np
PI=np.pi
# ---------- skeleton: name, parent, world rest position. All rest rotations are identity. +Z forward, +X = left
BONES=[('Hips',None,(0,.98,0)),('Spine','Hips',(0,1.06,0)),('Chest','Spine',(0,1.24,0)),('Head','Chest',(0,1.52,0))]
for s,x in (('Left',1),('Right',-1)):
    BONES+=[(s+'UpLeg','Hips',(.10*x,.94,0)),(s+'Leg',s+'UpLeg',(.10*x,.52,0)),(s+'Foot',s+'Leg',(.10*x,.09,0)),
            (s+'Arm','Chest',(.235*x,1.42,0)),(s+'ForeArm',s+'Arm',(.235*x,1.14,0))]
NAMES=[b[0] for b in BONES];IX={n:i for i,n in enumerate(NAMES)};POS={n:np.array(p,float) for n,_,p in BONES}
L1,L2,ANKLE=.42,.43,.09
# ---------- mesh: every part follows one bone
MATS=[('skin',(.55,.33,.22)),('shirt',(.05,.16,.32)),('pants',(.06,.06,.08)),('shoes',(.45,.12,.03)),('hair',(.03,.02,.015)),('eyes',(.01,.01,.01))]
geo={m:{'P':[],'N':[],'J':[],'I':[]} for m,_ in MATS}
def put(mat,bone,P,N,I):
    g=geo[mat];base=len(g['P']);g['P']+=list(P);g['N']+=list(N);g['J']+=[IX[bone]]*len(P);g['I']+=[base+i for i in I]
def ball(mat,bone,c,r,seg=14,ring=9,lo=-PI/2):
    P=[];N=[];I=[];r=np.array(r,float)
    for a in range(ring+1):
        v=lo+(PI/2-lo)*a/ring
        for b in range(seg+1):
            u=2*PI*b/seg;n=np.array([np.cos(v)*np.sin(u),np.sin(v),np.cos(v)*np.cos(u)])
            P.append(np.array(c)+n*r);m=n/r;N.append(m/np.linalg.norm(m))
    for a in range(ring):
        for b in range(seg):
            i=a*(seg+1)+b;I+=[i,i+1,i+seg+2,i,i+seg+2,i+seg+1]
    put(mat,bone,P,N,I)
def tube(mat,bone,y0,y1,x,z,r0,r1,flat=1.0,seg=14):
    P=[];N=[];I=[]
    for y,r in ((y0,r0),(y1,r1)):
        for b in range(seg+1):
            u=2*PI*b/seg;P.append((x+r*np.sin(u),y,z+r*flat*np.cos(u)));n=np.array([np.sin(u),(r0-r1)/(y1-y0),np.cos(u)/flat]);N.append(n/np.linalg.norm(n))
    for b in range(seg):
        i=b;I+=[i,i+1,i+seg+2,i,i+seg+2,i+seg+1]
    put(mat,bone,P,N,I)
def box(mat,bone,lo,hi):
    lo=np.array(lo,float);hi=np.array(hi,float)
    for axis in range(3):
        for side in (0,1):
            u,v=(axis+1)%3,(axis+2)%3;q=[]
            for a,b in ((0,0),(1,0),(1,1),(0,1)):
                p=np.zeros(3);p[axis]=(lo,hi)[side][axis];p[u]=(lo,hi)[a][u];p[v]=(lo,hi)[b][v];q.append(p)
            n=np.zeros(3);n[axis]=1 if side else -1
            if not side:q=q[::-1]
            put(mat,bone,q,[n]*4,[0,1,2,0,2,3])
ball('pants','Hips',(0,.96,0),(.165,.11,.115))
tube('shirt','Spine',1.01,1.27,0,0,.14,.165,.68);ball('shirt','Spine',(0,1.05,0),(.142,.06,.097))
tube('shirt','Chest',1.23,1.42,0,0,.165,.19,.64);ball('shirt','Chest',(0,1.42,0),(.19,.08,.122),lo=0)
tube('skin','Head',1.47,1.56,0,0,.055,.052)
ball('skin','Head',(0,1.645,0),(.105,.125,.11))
ball('hair','Head',(0,1.665,-.012),(.114,.12,.118),lo=.18)
for x in (-.038,.038):ball('eyes','Head',(x,1.655,.104),(.012,.012,.008),8,6)
for s,x in (('Left',1),('Right',-1)):
    ball('pants',s+'UpLeg',(.10*x,.93,0),(.085,.085,.085));tube('pants',s+'UpLeg',.52,.93,.10*x,0,.063,.085)
    ball('pants',s+'Leg',(.10*x,.52,0),(.064,.064,.064));tube('pants',s+'Leg',.12,.52,.10*x,0,.045,.062)
    ball('skin',s+'Leg',(.10*x,.11,0),(.044,.044,.044))
    box('shoes',s+'Foot',(.10*x-.058,0,-.06),(.10*x+.058,.11,.17))
    ball('shirt',s+'Arm',(.235*x,1.41,0),(.066,.066,.066));tube('shirt',s+'Arm',1.24,1.41,.235*x,0,.05,.064)
    tube('skin',s+'Arm',1.14,1.25,.235*x,0,.038,.046);ball('skin',s+'ForeArm',(.235*x,1.14,0),(.039,.039,.039))
    tube('skin',s+'ForeArm',.90,1.14,.235*x,0,.028,.039);ball('skin',s+'ForeArm',(.235*x,.855,.008),(.032,.062,.045))
# ---------- motion. Positive rotation about X swings a hanging limb backwards.
def ik(y,z):
    d=min(np.hypot(y,z),L1+L2-1e-5)
    k=np.arccos(np.clip((d*d-L1*L1-L2*L2)/(2*L1*L2),-1,1))
    return np.arctan2(-z,-y)-np.arctan2(L2*np.sin(k),L1+L2*np.cos(k)),k
def gait(u,speed,T,duty,hip,lift):
    """ankle (height, forward) for a leg at phase u; during stance it moves back at exactly `speed`"""
    half=speed*T*duty/2
    if u<duty: return ANKLE,half-speed*T*u
    s=(u-duty)/(1-duty);return ANKLE+lift*np.sin(PI*s),-half+2*half*(1-np.cos(PI*s))/2
def legs(p,side,hip_y,y,z):
    a,k=ik(y-(hip_y-.04),z);p[side+'UpLeg']=a;p[side+'Leg']=k;p[side+'Foot']=-(a+k)
def frame(name,t,dur):
    u=t/dur;p={n:0.0 for n in NAMES};w=2*PI*u
    if name=='idle':
        hip=.975+.003*np.sin(w)
        for s in ('Left','Right'):
            legs(p,s,hip,ANKLE,0);p[s+'Arm']=.02*np.sin(w);p[s+'ForeArm']=-.12
        p['Chest']=.01*np.sin(w)
    elif name in ('walk','run'):
        speed,T,duty,lift,drop,swing,elbow,lean=(1.4,.8,.6,.10,.905,.45,-.3,.05) if name=='walk' else (4.8,.6,.28,.26,.87,.85,-1.5,.22)
        hip=drop+(.012 if name=='walk' else .02)*(1-np.cos(2*w))/2
        for s,off in (('Left',0),('Right',.5)):
            ph=(u+off)%1;y,z=gait(ph,speed,T,duty,hip,lift);legs(p,s,hip,y,z)
            sw=np.cos(2*PI*ph);p[s+'Arm']=swing*sw;p[s+'ForeArm']=elbow
        p['Spine']=lean
    else:
        k=min(u*2,1.0) if name=='unarmed_jump' else 1.0;hip=.96
        for s,lead in (('Left',1),('Right',.6)):
            a=-.55*k*lead;knee=.95*k*lead;p[s+'UpLeg']=a;p[s+'Leg']=knee;p[s+'Foot']=-(a+knee)*.6
            p[s+'Arm']=-1.0*k if name=='unarmed_jump' else -.45+.05*np.sin(w);p[s+'ForeArm']=-.5
    return hip,p
CLIPS={'idle':2.4,'walk':.8,'run':.6,'unarmed_jump':.55,'fall':1.2}
# ---------- GLB writer
def main(path='mannequin.glb'):
    blob=bytearray();views=[];accs=[]
    def acc(a,ctype,typ,minmax=False):
        dt={5126:np.float32,5123:np.uint16,5121:np.uint8}[ctype];a=np.asarray(a,dt)
        while len(blob)%4:blob.append(0)
        views.append({'buffer':0,'byteOffset':len(blob),'byteLength':a.nbytes});blob.extend(a.tobytes())
        x={'bufferView':len(views)-1,'componentType':ctype,'count':len(a),'type':typ}
        if minmax:x['min']=np.atleast_1d(a.min(0)).tolist();x['max']=np.atleast_1d(a.max(0)).tolist()
        accs.append(x);return len(accs)-1
    nodes=[]
    for n,par,p in BONES:
        nodes.append({'name':n,'translation':[round(float(v),6) for v in POS[n]-(POS[par] if par else 0)]})
    for n,par,_ in BONES:
        if par:nodes[IX[par]].setdefault('children',[]).append(IX[n])
    prims=[]
    for i,(m,_) in enumerate(MATS):
        g=geo[m];n=len(g['P']);J=np.zeros((n,4));J[:,0]=g['J'];W=np.zeros((n,4));W[:,0]=1
        prims.append({'attributes':{'POSITION':acc(g['P'],5126,'VEC3',True),'NORMAL':acc(g['N'],5126,'VEC3'),
            'JOINTS_0':acc(J,5121,'VEC4'),'WEIGHTS_0':acc(W,5126,'VEC4'),'TEXCOORD_0':acc(np.zeros((n,2)),5126,'VEC2')},
            'indices':acc(np.array(g['I'])[:,None],5123,'SCALAR'),'material':i})
    ibm=[]
    for n in NAMES:
        M=np.eye(4);M[:3,3]=-POS[n];ibm.append(M.T.ravel())
    anims=[]
    for name,dur in CLIPS.items():
        ts=np.linspace(0,dur,int(round(dur*120))+1);F=[frame(name,t,dur) for t in ts]
        ti=acc(ts[:,None],5126,'SCALAR',True);samplers=[];channels=[]
        def channel(node,path,out,typ):
            samplers.append({'input':ti,'output':acc(out,5126,typ),'interpolation':'LINEAR'})
            channels.append({'sampler':len(samplers)-1,'target':{'node':node,'path':path}})
        for b in NAMES:  # every clip keys every bone
            channel(IX[b],'rotation',[[np.sin(p[b]/2),0,0,np.cos(p[b]/2)] for _,p in F],'VEC4')
        channel(IX['Hips'],'translation',[[0,h,0] for h,_ in F],'VEC3')
        anims.append({'name':name,'samplers':samplers,'channels':channels})
    mesh_node=len(nodes);nodes.append({'name':'Body','mesh':0,'skin':0})
    j={'asset':{'version':'2.0','generator':'F-EngineTest tools/make_character.py'},'scene':0,'scenes':[{'nodes':[0,mesh_node]}],
       'nodes':nodes,'meshes':[{'primitives':prims}],'skins':[{'joints':list(range(len(NAMES))),'inverseBindMatrices':acc(ibm,5126,'MAT4'),'skeleton':0}],
       'materials':[{'name':m,'pbrMetallicRoughness':{'baseColorFactor':[*c,1],'metallicFactor':0,'roughnessFactor':.85}} for m,c in MATS],
       'animations':anims,'accessors':accs,'bufferViews':views}
    while len(blob)%4:blob.append(0)
    j['buffers']=[{'byteLength':len(blob)}]
    js=json.dumps(j,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
    open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(blob))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(blob),0x004E4942)+bytes(blob))
if __name__=='__main__': main()
