# Writes the GUARD constant of main.gd from the shoe mesh in mannequin.glb (run from project root).
# Each point keeps all its skin weights. The engine test does NOT read this data.
import numpy as np,re
exec(open('tools/glb_lib.py').read())
j,b=load('mannequin.glb');pr=prims(j,b);sh=[p for p in pr if p['name']=='shoes'][0]
s=j['skins'][0];ib=acc(j,b,s['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
# each shoe is a rigid box: its corners give the lowest point of the mesh in every pose
_,first=np.unique(sh['P'].round(5),axis=0,return_index=True);pick=[int(v) for v in first]
rows=[]
for v in sorted(pick):
    parts=[]
    for k,w in zip(sh['J'][v],sh['Wt'][v]):
        if w>1e-4:
            p=(ib[k]@np.r_[sh['P'][v],1])[:3];name=j['nodes'][s['joints'][k]]['name'].replace(':','_')
            parts.append('["%s",%.5f,Vector3(%.5f,%.5f,%.5f)]'%(name,w,*p))
    rows.append('['+','.join(parts)+']')
src=open('main.gd').read()
line='const GUARD=['+','.join(rows)+']\n'
src,n=re.subn(r'const (SOLE=\{|GUARD=\[).*\n',lambda m:line,src)
assert n==1
open('main.gd','w').write(src);print('guard vertices',len(rows))
