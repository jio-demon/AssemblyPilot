from pathlib import Path
import argparse
import json
from intake import inspect
from planner import Panel,solve
from eda import digest
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports'
CASES=ROOT/'stage0/cases'
def run(file,out=OUT,override=None):
    info=dict(case=file.stem,issues=[],release=False,stage=1,status='review')
    try:
        c=json.loads(file.read_text(encoding='utf8')) if override is None else override
        info.update(revision=c['revision'],case_sha=digest(file) if override is None else 'in-memory')
        g=inspect(c,file.parent,out,info)
        if info['issues']:return info
        panel=Panel(c,g,info)
        solve(panel,info)
    except Exception as e:
        info['issues'].append(type(e).__name__+' '+str(e)[:350])
        info['status']='review'
    return info
def write_json(file, data):
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')


def main():
    parser=argparse.ArgumentParser(description='R0.3 装配验证。默认运行全套对照并生成报告')
    parser.add_argument('case', nargs='?', type=Path, help='单个案例，结果输出为标准 JSON')
    args=parser.parse_args()
    if args.case:
        result=run(args.case.resolve())
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0 if result['status'] in ('feasible','reorder') else 2
    from acceptance import verify
    from report import build
    OUT.mkdir(exist_ok=True)
    results={}
    for name in ('D1','D2','A','B','C','C2'):
        result=run(CASES/(name+'.json'))
        results[name]=result
        write_json(OUT/(name+'.json'),result)
        print(name,result['status'],result.get('legal'),*result['issues'])
    record=verify(results,CASES,run)
    write_json(OUT/'verification.json',record)
    build(results,record,OUT/'index.html')
    failed=[name for name,passed in record['checks'].items() if not passed]
    print(len(record['checks'])-len(failed),'/',len(record['checks']),'checks',*failed)
    return 1 if failed else 0


if __name__=='__main__':
    raise SystemExit(main())
