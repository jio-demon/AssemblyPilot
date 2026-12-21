from pathlib import Path
import re,html
def norm(s):
 s=re.sub('(?is)<(script|style|svg)\\b[^>]*>.*?</\\1>', '', s)
 s=re.sub('(?i)</(h.|p|div|li|tr|section|br|aside|header)>', '\n',s)
 return '\n'.join(' '.join(x.split()) for x in html.unescape(re.sub('<[^>]+>','',s)).splitlines() if x.strip())
if __name__=='__main__':
 for p in Path('.').glob('*.html'):
  s=p.read_text('utf8')
  if 'cli' in p.name:s=s[s.find('<main'):]
  t=norm(s)
  p.with_suffix('.txt').write_text(t,'utf8')
  print(p,len(s),len(t))
