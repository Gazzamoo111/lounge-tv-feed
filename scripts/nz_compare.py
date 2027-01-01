import importlib,json,re
c=importlib.import_module('catalogue-cleanup')
s=c.sync
r=c.client()
p,_=s.active(r,s.PROD)
def read(rel,k):
    return s.get(r,s.PROD,'releases/'+rel+'/'+k)[0]
def check(rel):
    m=read(rel,s.PLAYLIST)
    h,*b=re.split(rb'(?m)(?=^#EXTINF:)',m)
    a=json.loads(read(rel,s.LIVE))
    nz=json.loads(read(rel,'catalog/by-category/1.json'))
    out={}
    for i,row in enumerate(a):
        if row['name'] in ['TVNZ 1','TVNZ 2','Three'] and str(row['category_id'])=='1':
            assert row in nz
            out[row['name']]=(i,row,b[i])
    return h,out
h,a=check('vcat-cleanup-36-50768579049-1')
g,b=check(p['release'])
print('NZCHECK',p['release'],h==g,len(a),len(b))
for name,(i,x,orig) in a.items():
    j,y,new=b[name]
    print('NZCHECK',name,i,j,'row changes',[k for k in x.keys()|y.keys() if x.get(k)!=y.get(k)],'full block equal',orig==new,'route equal',orig.splitlines()[1:]==new.splitlines()[1:])
    attrs=lambda entry:dict(re.findall(rb'([a-z-]+)="([^"]*)"',entry.splitlines()[0]))
    print('NZCHECK attributes changed',[k for k in attrs(orig).keys()|attrs(new).keys() if attrs(orig).get(k)!=attrs(new).get(k)])
