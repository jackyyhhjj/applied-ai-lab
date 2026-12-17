"""基于开发集与冻结集的离线对照；不调用云模型，不用于推断真实生产准确率。"""
from pathlib import Path
import hashlib,json,math,sys,time
from datetime import datetime,timezone,timedelta
from campus_agent import KnowledgeBase,FeedbackAnalyzer

ROOT=Path(__file__).resolve().parent
def timestamp():return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def wilson(success,n,z=1.959963984540054):
    if not n:return [0,0]
    p=success/n;d=1+z*z/n;center=(p+z*z/(2*n))/d;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(center-half,4),round(center+half,4)]
def macro_f1(rows):
    scores=[]
    for label in ['正面','负面','中性']:
        tp=sum(r['predicted']==label and r['expected']==label for r in rows)
        fp=sum(r['predicted']==label and r['expected']!=label for r in rows)
        fn=sum(r['predicted']!=label and r['expected']==label for r in rows)
        scores.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    return round(sum(scores)/3,4)
def run(data,version):
    kb=KnowledgeBase();analyzer=FeedbackAnalyzer();retrieval=[];sentiment=[]
    for x in data['retrieval']:
        start=time.perf_counter();hits=kb.search(x['query'],version=version)
        predicted=hits[0]['id'] if hits else None
        retrieval.append(dict(x,predicted=predicted,correct=predicted==x['expected_id'],latency_ms=round((time.perf_counter()-start)*1000,3),hits=[{'id':h['id'],'score':h['score']} for h in hits]))
    for x in data['sentiment']:
        result=analyzer.analyze([x['text']],version=version)['items'][0]
        sentiment.append({'id':x['id'],'text':x['text'],'expected':x['label'],'predicted':result['label'],'correct':result['label']==x['label'],'evidence':result['evidence']})
    rc=sum(r['correct'] for r in retrieval);sc=sum(r['correct'] for r in sentiment)
    answerable=[r for r in retrieval if r['expected_id'] is not None];unanswerable=[r for r in retrieval if r['expected_id'] is None]
    return {'version':version,'retrieval':{'correct':rc,'total':len(retrieval),'accuracy':rc/len(retrieval),'wilson_95':wilson(rc,len(retrieval)),
        'answerable_accuracy':sum(r['correct'] for r in answerable)/len(answerable) if answerable else None,
        'unanswerable_rejection':sum(r['predicted'] is None for r in unanswerable)/len(unanswerable) if unanswerable else None,'rows':retrieval},
        'sentiment':{'correct':sc,'total':len(sentiment),'accuracy':sc/len(sentiment),'macro_f1':macro_f1(sentiment),'wilson_95':wilson(sc,len(sentiment)),'rows':sentiment}}
def main():
    (ROOT/'results').mkdir(exist_ok=True)
    ROOT.joinpath('results').mkdir(exist_ok=True)
    devpath=ROOT/'data/development.json';dev=load(devpath)
    v1=run(dev,'v1');v2=run(dev,'v2')
    output={'timestamp':timestamp(),'purpose':'开发集对照，不是测试集成绩','source_sha256':sha(devpath),'v1':v1,'v2':v2}
    (ROOT/'results/development_comparison.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print('DEV',json.dumps({v:{t:output[v][t]['accuracy'] for t in ('retrieval','sentiment')} for v in ('v1','v2')}))
    if '--frozen' not in sys.argv:return
    target=ROOT/'results/evaluation.json'
    if target.exists() and '--force' not in sys.argv:
        print('Frozen evaluation already exists; preserving it. Explicit --force reruns the same fixed protocols.');return
    testpath=ROOT/'data/evaluation_frozen.json';data=load(testpath)
    # Independent dataset author used a compatible label field contract.
    for x in data['retrieval']:
        if 'expected_id' not in x and 'expected' in x:x['expected_id']=x['expected']
    result={'timestamp':timestamp(),'constructed_dataset':True,'limitation':'人工自建小样本、单次固定协议；未用于规则调参，不代表真实学校用户总体。','dataset_sha256':sha(testpath),'development_sha256':sha(devpath),
        'knowledge_sha256':sha(ROOT/'data/knowledge.json'),'core_sha256':sha(ROOT/'campus_agent/core.py'),
        'v1_protocol':'原始TF-IDF第一名，无阈值/别名/领域拒答；简单正负情感词计数。',
        'v2_protocol':'固定别名扩展+0.12检索阈值+明确不支持事实拒答；否定短语与转折后分句优先。',
        'v1':run(data,'v1'),'v2':run(data,'v2')}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('FROZEN',json.dumps({v:{t:result[v][t]['accuracy'] for t in ('retrieval','sentiment')} for v in ('v1','v2')}))
if __name__=='__main__':main()
