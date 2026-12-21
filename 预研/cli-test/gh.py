import json,glob,urllib.request,urllib.parse,concurrent.futures,pathlib
items={i['full_name']:i for f in glob.glob('repos*.json') for i in json.load(open(f,encoding='utf8'))['items']}
def check(q):
 url="https://api.github.com/search/repositories?q="+urllib.parse.quote('"嘉立创EDA AI生态热身赛" in:readme '+q)+'&per_page=50'
 try:
  with urllib.request.urlopen(url,timeout=12) as resp:j=json.load(resp)
  print(q,j['total_count'],', '.join(x['full_name'] for x in j['items'][:18]),flush=True)
  return q,[x['full_name'] for x in j['items']]
 except Exception as e:print(q,e);return q,[]
with concurrent.futures.ThreadPoolExecutor(3) as pool:
 r=dict(pool.map(check,['螺丝刀','插拔','装配顺序','针床','治具','插头','可装配性','拆装']))
json.dump(r,open('search-results.json','w'),ensure_ascii=True)
