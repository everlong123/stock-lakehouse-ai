import json,collections
p='backend/.pytest_cache/v/cache/nodeids'
ids=json.load(open(p,encoding='utf8'))
c=collections.Counter(x.split('::')[0].replace('backend\\tests\\','') for x in ids)
print('total',len(ids))
for k,v in c.most_common(): print(f'{v:4} {k}')
