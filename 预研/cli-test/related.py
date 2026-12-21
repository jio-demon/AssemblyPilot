import re,urllib.request,concurrent.futures,pathlib,json
def read(repo):
 url='https://raw.githubusercontent.com/'+repo+'/HEAD/README.md'
 try:
  s=urllib.request.urlopen(url,timeout=12).read().decode('utf8')
  lines=s.splitlines()
  focus=[l.strip()[:175] for l in lines if re.search('螺丝刀|插拔|插头|装配顺序|碰撞|运动路径|装配路径|装入|扫掠|紧固|拧紧|避让|旋具|装配过程|装配工具|针床|治具|装配可达',l)]
  return (repo,len(s),lines[0][:80],focus[:5])
 except Exception as e:return (repo,str(e))
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 r=list(pool.map(read,'Eisem/pcb-enclosure-clearance humbertcleopatr-hash/mechpcb-studio Surr3nder1900/casefit rtd-Ds/mecheda-sync 1531561/shellsync microcontrollerYuki/easyeda-pcb-fit-check dzsyyds/eprj3-jigcraft XinOrigin/pogoforge Edward-e-o/Shell2Eprj-JLCEDA-MCAD liyufuxin/Far-Bridge cdh66666/lev-orb C29999/pcb-jlc-design.2.0'.split()))
for x in r:print(x)
pathlib.Path('readme-notes.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
