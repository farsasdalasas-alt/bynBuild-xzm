import json,struct,io,numpy as np
from PIL import Image,ImageDraw
def load(p):
    d=open(p,'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);return j,bytearray(d[28+n:])
T={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}
N={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def acc(j,b,i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t=T[a['componentType']];k=N[a['type']]
    off=v.get('byteOffset',0)+a.get('byteOffset',0);st=v.get('byteStride',0) or k*np.dtype(t).itemsize
    r=np.array([np.frombuffer(b,t,k,off+x*st) for x in range(a['count'])])
    if a.get('normalized'): r=r/np.iinfo(t).max
    return r
def qm(q):
    x,y,z,w=q/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def pose(j,b,an,t):
    loc=[{'translation':np.array(n.get('translation',[0,0,0]),float),'rotation':np.array(n.get('rotation',[0,0,0,1]),float),'scale':np.array(n.get('scale',[1,1,1]),float)} for n in j['nodes']]
    if an:
        a=[x for x in j['animations'] if x['name']==an][0]
        for c in a['channels']:
            s=a['samplers'][c['sampler']];ti=acc(j,b,s['input'])[:,0];v=acc(j,b,s['output']);p=c['target']['path']
            i=min(max(np.searchsorted(ti,t,'right')-1,0),len(ti)-1);h=min(i+1,len(ti)-1)
            f=0 if h==i else np.clip((t-ti[i])/(ti[h]-ti[i]),0,1);q=v[h]
            if p=='rotation' and np.dot(v[i],q)<0:q=-q
            loc[c['target']['node']][p]=v[i]*(1-f)+q*f
    W={}
    def rec(i,P):
        l=loc[i];M=np.eye(4);M[:3,:3]=qm(l['rotation'])*l['scale'];M[:3,3]=l['translation'];W[i]=P@M
        for c in j['nodes'][i].get('children',[]):rec(c,W[i])
    for r in j['scenes'][j.get('scene',0)]['nodes']:rec(r,np.eye(4))
    return W
def prims(j,b):
    out=[]
    for m in j['meshes']:
        for p in m['primitives']:
            a=p['attributes'];mat=j['materials'][p['material']]
            out.append(dict(name=mat.get('name'),P=acc(j,b,a['POSITION']).astype(float),J=acc(j,b,a['JOINTS_0']).astype(int),Wt=acc(j,b,a['WEIGHTS_0']).astype(float),UV=acc(j,b,a['TEXCOORD_0']),I=acc(j,b,p['indices'])[:,0].astype(int).reshape(-1,3),mat=mat,prim=p))
    return out
def skin(j,b,pr,W):
    s=j['skins'][0];ib=acc(j,b,s['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    M=np.array([W[n]@ib[k] for k,n in enumerate(s['joints'])])
    out=[]
    for p in pr:
        V=np.c_[p['P'],np.ones(len(p['P']))]
        out.append(np.einsum('vk,vkij,vj->vi',p['Wt'],M[p['J']],V)[:,:3])
    return out
def texture(j,b,m):
    t=m.get('pbrMetallicRoughness',{}).get('baseColorTexture')
    if not t:return None
    im=j['images'][j['textures'][t['index']]['source']];v=j['bufferViews'][im['bufferView']];o=v.get('byteOffset',0)
    return np.array(Image.open(io.BytesIO(bytes(b[o:o+v['byteLength']]))).convert('RGBA'))/255.
def render(j,b,pr,an,t,az,W=360,H=520):
    img=np.ones((H,W,3))*np.array([.55,.7,.85]);z=np.full((H,W),-1e9)
    c,s=np.cos(az),np.sin(az);R=np.array([[c,0,-s],[0,1,0],[s,0,c]]);k=H/2.1
    gy=int(H-20);img[gy:]=[.35,.4,.35]
    for p,V in zip(pr,skin(j,b,pr,pose(j,b,an,t))):
        V=V@R.T;X=np.c_[W/2+V[:,0]*k,gy-V[:,1]*k,V[:,2]];tx=texture(j,b,p['mat'])
        col=np.array(p['mat'].get('pbrMetallicRoughness',{}).get('baseColorFactor',[1,1,1,1]))
        for tri in p['I']:
            a,bb,cc=X[tri];x0,y0=np.floor(np.minimum(np.minimum(a,bb),cc)[:2]).astype(int);x1,y1=np.ceil(np.maximum(np.maximum(a,bb),cc)[:2]).astype(int)
            x0,y0=max(x0,0),max(y0,0);x1,y1=min(x1,W-1),min(y1,H-1)
            den=(bb[1]-cc[1])*(a[0]-cc[0])+(cc[0]-bb[0])*(a[1]-cc[1])
            if abs(den)<1e-9 or x1<x0 or y1<y0:continue
            yy,xx=np.mgrid[y0:y1+1,x0:x1+1]+.5
            u=((bb[1]-cc[1])*(xx-cc[0])+(cc[0]-bb[0])*(yy-cc[1]))/den;v=((cc[1]-a[1])*(xx-cc[0])+(a[0]-cc[0])*(yy-cc[1]))/den;w=1-u-v
            d=u*a[2]+v*bb[2]+w*cc[2];zz=z[y0:y1+1,x0:x1+1];m=(u>=0)&(v>=0)&(w>=0)&(d>zz)
            if not m.any():continue
            nr=np.cross(V[tri[1]]-V[tri[0]],V[tri[2]]-V[tri[0]]);nr/=np.linalg.norm(nr)+1e-12
            sh=.55+.45*abs(nr@np.array([.3,.4,.87]))
            if tx is not None:
                uv=u[m,None]*p['UV'][tri[0]]+v[m,None]*p['UV'][tri[1]]+w[m,None]*p['UV'][tri[2]]
                th,tw=tx.shape[:2];px=tx[(np.mod(uv[:,1],1)*(th-1)).astype(int),(np.mod(uv[:,0],1)*(tw-1)).astype(int)]
                keep=px[:,3]>.5 if p['mat'].get('alphaMode') in('MASK','BLEND') else np.ones(len(px),bool)
                idx=np.nonzero(m);idx=(idx[0][keep],idx[1][keep]);px=px[keep]
                img[y0:y1+1,x0:x1+1][idx]=px[:,:3]*col[:3]*sh;zz[idx]=d[idx]
            else:
                img[y0:y1+1,x0:x1+1][m]=col[:3]*sh;zz[m]=d[m]
    return Image.fromarray((img.clip(0,1)*255).astype(np.uint8))
def sheet(path,out,shots):
    j,b=load(path);pr=prims(j,b);S=Image.new('RGB',(360*4,520*((len(shots)+3)//4)),'white')
    for i,(an,t,az) in enumerate(shots):
        im=render(j,b,pr,an,t,az);ImageDraw.Draw(im).text((8,8),f"{an or 'bind'} t={t} az={az}",fill='black');S.paste(im,(360*(i%4),520*(i//4)))
    S.save(out)
SHOTS=[('idle',0,0),('idle',0,1.57),('idle',0,3.14),('walk',.33,.6),('run',.23,1.57),('unarmed_jump',.4,.6),('fall',.5,0),('land',.2,.6)]
