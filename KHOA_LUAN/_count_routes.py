import sys
sys.path.insert(0,'backend')
from app.main import app
from collections import Counter
routes=[]
for r in app.routes:
    methods=sorted((r.methods or [])-{'HEAD','OPTIONS'})
    if r.path.startswith('/api/v1/'):
        for m in methods: routes.append((m,r.path,getattr(r,'name','')))
print('count',len(routes))
print('groups',len(set(x[1].split('/')[3] for x in routes)) if routes else 0)
for k,v in Counter(x[1].split('/')[3] for x in routes).items(): print(k,v)
