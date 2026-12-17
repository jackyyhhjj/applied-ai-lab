"""离线检索、规则调度、反馈分析和经确认的本地草稿存储。

所有知识是人工构造教学样例；默认调度器不是大语言模型。
本模块只依赖标准库，并将证据/动作暴露给界面用于解释。
"""
from __future__ import annotations
import csv
import hashlib
import io
import json
import math
import re
import sqlite3
import uuid
from contextlib import contextmanager
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TZ = timezone(timedelta(hours=8))

def now():
    return datetime.now(TZ).isoformat(timespec='seconds')

def tokens(text):
    text=text.lower()
    return re.findall(r'[a-z0-9]+',text)+[text[i:i+2] for i in range(len(text)-1) if re.fullmatch(r'[\u4e00-\u9fff]{2}',text[i:i+2])]

class KnowledgeBase:
    ALIASES={
        '饭卡':'校园卡','一卡通':'校园卡','借书':'图书馆借阅','还书':'图书馆借阅','续借':'图书馆借阅',
        '占座':'座位预约','自习室':'图书馆座位预约','寝室':'宿舍','修灯':'宿舍设施报修 照明',
        '灯坏':'宿舍设施报修 照明','水管':'宿舍设施报修 漏水','水龙头':'宿舍设施报修',
        '上不了网':'校园网络故障','断网':'校园网络故障','wifi':'校园网络故障','连不上网':'校园网络故障',
        '在校证明':'在读证明','学生证明':'学籍证明','退选':'课程退课','补选':'课程选课',
        '餐厅':'食堂','菜凉':'食堂意见反馈','饭凉':'食堂意见反馈','丢东西':'失物招领',
        '捡到':'失物招领','球馆':'体育场馆预约','奖学金':'奖助学金申请','助学金':'奖助学金申请',
        '心理老师':'心理咨询预约'
    }
    # Unsupported facts are excluded even if they share terms with a knowledge record.
    UNSUPPORTED=('股票','股价','天气','今日菜单','今天吃什么','今日菜价','今天多少钱','实时价格','量子','相对论','我叫什么','私人姓名','谁是校长','具体截止日期','具体名额','实时课表')
    def __init__(self,path=None):
        data=json.loads(Path(path or ROOT/'data/knowledge.json').read_text(encoding='utf-8'))
        self.records=data['records'];self.notice=data['notice'];self.version=data['version']
        self.documents=[r['title']+' '+ ' '.join(r['tags'])+' '+r['text'] for r in self.records]
        counts=[Counter(tokens(t)) for t in self.documents]
        self.idf={t:math.log((1+len(counts))/(1+sum(t in c for c in counts)))+1 for c in counts for t in c}
        self.vectors=[self._vector(c) for c in counts]
    def _vector(self,c):
        v={t:(1+math.log(n))*self.idf[t] for t,n in c.items() if t in self.idf}
        norm=math.sqrt(sum(x*x for x in v.values())) or 1
        return {t:x/norm for t,x in v.items()}
    def search(self,query,top_k=3,version='v2'):
        if not isinstance(query,str) or not query.strip() or len(query)>500:return []
        if not isinstance(top_k,int) or isinstance(top_k,bool) or top_k<1 or top_k>5:return []
        if version not in ('v1','v2'):return []
        normalized=query.strip().lower()
        if version=='v2':
            if any(x in normalized for x in self.UNSUPPORTED):return []
            for word,addition in self.ALIASES.items():
                if word in normalized:normalized+=' '+addition
        q=self._vector(Counter(tokens(normalized)))
        scored=[]
        for record,vector in zip(self.records,self.vectors):
            score=sum(x*vector.get(t,0) for t,x in q.items())
            scored.append(dict(record,score=round(score,6)))
        scored.sort(key=lambda r:(-r['score'],r['id']))
        if version=='v2':
            scored=[r for r in scored if r['score']>=0.12]
        return scored[:top_k]

class FeedbackAnalyzer:
    POS=('满意','喜欢','方便','干净','安静','热情','及时','充足','好吃','耐心','清楚','顺畅','友好','整洁','很棒','优秀','高效','舒适','快捷','不错','靠谱','认真','表扬','实惠','好评','好用','细心','解决了','改善')
    NEG=('失望','难吃','脏','吵','太慢','冷漠','排队','拥挤','故障','坏了','漏水','断网','差劲','糟糕','昂贵','麻烦','敷衍','不便','投诉','太贵','恶劣','难用','延误','过长','不清楚','无效','差评','卡顿','冷饭','饭凉','迟到','生气','不满意')
    NEGATORS=('不','没','没有','并不','并没有','不是','未','毫不','不太')
    # Explicit common phrases avoid splitting a negative phrase into an unrelated positive word.
    PHRASES={'不满意':-1,'不喜欢':-1,'不方便':-1,'不干净':-1,'不安静':-1,'不及时':-1,'不耐心':-1,'不清楚':-1,'不好吃':-1,'不好用':-1,'不靠谱':-1,'不差':1,'不难吃':1,'没有失望':1,'没有故障':1,'没故障':1,'不再漏水':1,'不再断网':1,'没再断网':1,'一点也不差':1,'不算差':1,'不是很满意':-1}
    def analyze(self,reviews,version='v2'):
        if version not in ('v1','v2'):raise ValueError('分析版本只能为v1或v2')
        if not isinstance(reviews,list) or len(reviews)>200:raise ValueError('请提供最多200条评价组成的列表')
        if any(not isinstance(t,str) or not t.strip() or len(t)>1000 for t in reviews):raise ValueError('每条评价须为1至1000字的非空文本')
        items=[];counts={'正面':0,'负面':0,'中性':0}
        for text in reviews:
            scan=text.strip();evidence=[];score=0
            if version=='v2':
                # A contrast clause normally carries the writer's final appraisal.
                clauses=re.split(r'但是|不过|然而|但|可是',scan)
                if len(clauses)>1:scan=clauses[-1];evidence.append('转折后分句优先')
                for phrase,val in sorted(self.PHRASES.items(),key=lambda x:-len(x[0])):
                    if phrase in scan:
                        score+=val;evidence.append(f'{phrase}:{val:+d}');scan=scan.replace(phrase,' ')
            for word,val in [(w,1) for w in self.POS]+[(w,-1) for w in self.NEG]:
                for match in re.finditer(re.escape(word),scan):
                    sign=val
                    if version=='v2':
                        prefix=scan[max(0,match.start()-4):match.start()]
                        if any(prefix.endswith(n) for n in self.NEGATORS):sign=-sign
                    score+=sign;evidence.append(f'{word}:{sign:+d}')
            label='正面' if score>0 else '负面' if score<0 else '中性'
            counts[label]+=1
            items.append({'text':text,'label':label,'score':score,'evidence':evidence or ['未命中情感词，按中性处理']})
        total=len(items)
        return {'items':items,'counts':counts,'total':total,'negative_ratio':counts['负面']/total if total else None,'denominator':'全部评价（包含中性）','method':'规则词典与否定/转折处理' if version=='v2' else '简单正负词计数','version':version}
    def parse_csv(self,raw):
        if isinstance(raw,bytes):
            if len(raw)>1_000_000:raise ValueError('CSV文件不得超过1MB')
            try:text=raw.decode('utf-8-sig')
            except UnicodeDecodeError:raise ValueError('请将CSV保存为UTF-8编码')
        elif isinstance(raw,str):text=raw
        else:raise ValueError('CSV输入类型不正确')
        reader=csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or 'text' not in reader.fieldnames:raise ValueError('CSV必须含text列')
        rows=[]
        for row in reader:
            if len(rows)>=200:raise ValueError('CSV最多200条评价')
            value=row.get('text','')
            if value and value.strip():rows.append(value.strip())
        return rows

class TicketStore:
    def __init__(self,db_path=None):
        self.db_path=Path(db_path or ROOT/'data/app.sqlite3')
        self.db_path.parent.mkdir(parents=True,exist_ok=True)
        with self._connect() as c:
            c.execute('CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY,created_at TEXT NOT NULL,category TEXT NOT NULL,location TEXT NOT NULL,problem TEXT NOT NULL,status TEXT NOT NULL,request_id TEXT UNIQUE NOT NULL)')
    @contextmanager
    def _connect(self):
        c=sqlite3.connect(self.db_path,timeout=10);c.row_factory=sqlite3.Row
        try:
            with c:yield c
        finally:c.close()
    def save(self,draft,request_id):
        for k in ('category','location','problem'):
            if not isinstance(draft.get(k),str) or not draft[k].strip():raise ValueError('草稿信息不完整')
        with self._connect() as c:
            old=c.execute('SELECT * FROM tickets WHERE request_id=?',(request_id,)).fetchone()
            if old:return dict(old)
            row={'id':'LOCAL-'+uuid.uuid4().hex[:10].upper(),'created_at':now(),'category':draft['category'],'location':draft['location'],'problem':draft['problem'],'status':'本地草稿，未向学校发送','request_id':request_id}
            c.execute('INSERT INTO tickets VALUES (:id,:created_at,:category,:location,:problem,:status,:request_id)',row)
            return row
    def list_tickets(self):
        with self._connect() as c:return [dict(r) for r in c.execute('SELECT * FROM tickets ORDER BY created_at DESC,id DESC')]
    def get(self,id):
        if not isinstance(id,str):return None
        with self._connect() as c:
            row=c.execute('SELECT * FROM tickets WHERE id=?',(id,)).fetchone()
            return dict(row) if row else None
    def export(self,id,directory=None):
        row=self.get(id)
        if not row:raise ValueError('未找到该本地草稿')
        directory=Path(directory or ROOT/'exports');directory.mkdir(parents=True,exist_ok=True)
        p=directory/f'{row["id"]}.md'
        lines=['# 本地报修草稿','',f'编号：{row["id"]}',f'创建时间：{row["created_at"]}',f'类别：{row["category"]}',f'地点：{row["location"]}',f'问题：{row["problem"]}',f'状态：{row["status"]}','','此文件仅为教学演示的本地草稿，不等于学校已受理。']
        p.write_text('\n'.join(lines),encoding='utf-8')
        j=p.with_suffix('.json');j.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
        return {'markdown':str(p),'json':str(j),'ticket':row}

class CampusAgent:
    tools=[
        {'type':'function','function':{'name':'search_knowledge','description':'查询虚构教学校园知识库，返回有K编号的证据；不含实时学校数据。','parameters':{'type':'object','properties':{'query':{'type':'string','maxLength':500}},'required':['query'],'additionalProperties':False}}},
        {'type':'function','function':{'name':'analyze_feedback','description':'对最多200条校园评价做本地情感分类和统计，比例分母包括中性。','parameters':{'type':'object','properties':{'reviews':{'type':'array','maxItems':200,'items':{'type':'string','maxLength':1000}}},'required':['reviews'],'additionalProperties':False}}},
        {'type':'function','function':{'name':'draft_ticket','description':'填写本地报修待确认草稿；不会提交、不会直接保存数据库。','parameters':{'type':'object','properties':{'location':{'type':'string'},'problem':{'type':'string'},'category':{'type':'string'}},'required':['location','problem','category'],'additionalProperties':False}}},
        {'type':'function','function':{'name':'get_ticket','description':'按本地编号读取已保存的报修草稿。','parameters':{'type':'object','properties':{'id':{'type':'string'}},'required':['id'],'additionalProperties':False}}}
    ]
    def __init__(self,db_path=None):
        self.kb=KnowledgeBase();self.analyzer=FeedbackAnalyzer();self.store=TicketStore(db_path)
        self.pending=None;self.last_saved=None;self.last_topic=None;self.history=[]
        self.session_id=uuid.uuid4().hex
    @property
    def state(self):
        return {'pending':dict(self.pending) if self.pending else None,'last_saved':self.last_saved,'last_topic':self.last_topic,'turns':len(self.history)}
    def execute_tool(self,name,args):
        try:
            if isinstance(args,str):args=json.loads(args)
            if not isinstance(args,dict):raise ValueError('工具参数必须是对象')
            schemas={t['function']['name']:t['function']['parameters'] for t in self.tools}
            if name not in schemas:raise ValueError('不支持的工具名称')
            if set(args)!=set(schemas[name]['required']):raise ValueError('参数缺失或含多余字段')
            if name=='search_knowledge':
                if not isinstance(args['query'],str) or not args['query'].strip() or len(args['query'])>500:raise ValueError('查询须为1至500字')
                hits=self.kb.search(args['query']);return {'hits':hits,'source_type':'虚构教学知识库'}
            if name=='analyze_feedback':return self.analyzer.analyze(args['reviews'])
            if name=='draft_ticket':
                if any(not isinstance(v,str) or len(v)>500 for v in args.values()):raise ValueError('草稿字段须为500字以内文本')
                self.pending={k:v.strip() for k,v in args.items()};self.pending['request_id']=uuid.uuid4().hex
                missing=[k for k in ('location','problem','category') if not self.pending[k]]
                return {'draft':{k:v for k,v in self.pending.items() if k!='request_id'},'missing':missing,'requires_confirmation':True,'saved':False}
            if name=='get_ticket':
                if not isinstance(args['id'],str) or len(args['id'])>100:raise ValueError('编号类型或长度不正确')
                return {'ticket':self.store.get(args['id'])}
        except (ValueError,TypeError,json.JSONDecodeError) as e:return {'error':str(e)}
    def _result(self,answer,trace=None,citations=None,status='ok'):
        result={'answer':answer,'trace':trace or [],'citations':citations or [],'status':status}
        self.history=(self.history+[result])[-8:]
        return result
    def _draft_answer(self):
        labels={'location':'地点（楼栋、房间或公共区域）','problem':'具体故障','category':'设施类别'}
        missing=[labels[k] for k in labels if not self.pending.get(k)]
        if missing:return '还需要补充：'+'、'.join(missing)+'。可输入“地点：A栋305；问题：水龙头漏水；类别：水电”。'
        return f'待确认本地草稿：地点={self.pending["location"]}；类别={self.pending["category"]}；问题={self.pending["problem"]}。\n信息完整后输入“确认保存”；输入“取消”可丢弃。当前尚未写入数据库，也没有向学校发送。'
    def _extract_draft(self,text):
        fields={}
        patterns={'location':r'(?:地点|位置)\s*[:：]\s*([^；;\n]+)','problem':r'(?:问题|故障)\s*[:：]\s*([^；;\n]+)','category':r'(?:类别|分类)\s*[:：]\s*([^；;\n]+)'}
        for k,pat in patterns.items():
            m=re.search(pat,text)
            if m:fields[k]=m.group(1).strip()
        if 'location' not in fields:
            m=re.search(r'(?:宿舍|寝室)?[A-Za-z0-9一二三四五六七八九十]+(?:栋|号楼|楼)(?:[0-9]{2,4}(?:室|房间)?)?',text)
            if m:fields['location']=m.group(0)
        if 'problem' not in fields and any(w in text for w in ('坏了','漏水','不亮','损坏','故障','无法','打不开','断网')):
            fields['problem']=text.strip()
        if 'category' not in fields:
            if any(w in text for w in ('水龙头','漏水','灯','插座','电')):fields['category']='水电设施'
            elif any(w in text for w in ('门锁','门坏','钥匙')):fields['category']='门窗设施'
            elif any(w in text for w in ('网络','断网','wifi')):fields['category']='网络设施'
        return fields
    def ask(self,text):
        if not isinstance(text,str) or not text.strip():return self._result('请输入要查询或处理的校园事务。',status='invalid_input')
        if len(text)>2000:return self._result('单次输入请控制在2000字以内。',status='invalid_input')
        text=text.strip();trace=[]
        if text in ('取消','取消报修','放弃','清空草稿'):
            self.pending=None;return self._result('已取消待确认草稿；没有新增保存记录。',status='cancelled')
        if text in ('确认保存','确认','保存草稿'):
            if not self.pending:
                return self._result('没有待确认草稿。'+(f'上次已保存为{self.last_saved}，不会重复新增。' if self.last_saved else '请先填写报修信息。'),status='no_pending')
            if any(not self.pending.get(k) for k in ('location','problem','category')):return self._result(self._draft_answer(),status='needs_info')
            saved=self.store.save(self.pending,self.pending['request_id']);self.last_saved=saved['id'];self.pending=None
            trace.append({'tool':'save_local_ticket','arguments':{'confirmed':True},'observation':saved})
            return self._result(f'已保存本地报修草稿，编号{saved["id"]}。此操作没有向学校发送。可输入“导出工单”生成Markdown和JSON文件。',trace,status='saved')
        if '导出' in text and any(w in text for w in ('工单','草稿','报修')):
            m=re.search(r'LOCAL-[A-Fa-f0-9]{10}',text);id=m.group(0).upper() if m else self.last_saved
            if not id:return self._result('当前会话没有可导出的已保存草稿。',status='not_found')
            try:
                result=self.store.export(id);trace.append({'tool':'export_local_ticket','arguments':{'id':id},'observation':result})
                return self._result(f'已生成本地文件：\n{result["markdown"]}\n{result["json"]}',trace,status='exported')
            except ValueError as e:return self._result(str(e),status='not_found')
        if self.pending is not None or (('报修' in text or '维修' in text) and any(w in text for w in ('我要','帮我','创建','登记','新建'))):
            if self.pending is None:self.pending={'location':'','problem':'','category':'','request_id':uuid.uuid4().hex}
            fields=self._extract_draft(text)
            if any(len(v)>500 for v in fields.values()):
                return self._result('地点、问题与类别各自不能超过500字；本次输入未写入草稿。',status='invalid_input')
            self.pending.update(fields)
            trace.append({'tool':'draft_ticket','arguments':{k:self.pending[k] for k in ('location','problem','category')},'observation':{'saved':False,'requires_confirmation':True}})
            return self._result(self._draft_answer(),trace,status='awaiting_confirmation' if all(self.pending.get(k) for k in ('location','problem','category')) else 'needs_info')
        if any(w in text for w in ('统计反馈','分析反馈','分析评价','统计评价','评价分析')):
            reviews=re.findall(r'[“「"](.*?)[”」"]',text)
            if not reviews:
                content=re.split(r'[:：]',text,maxsplit=1)[-1]
                reviews=[s.strip(' -0123456789.、') for s in re.split(r'\n|；|;',content) if s.strip()]
            result=self.execute_tool('analyze_feedback',{'reviews':reviews})
            trace.append({'tool':'analyze_feedback','arguments':{'reviews':reviews},'observation':result})
            if 'error' in result:return self._result(result['error'],trace,status='invalid_input')
            ratio=f'{result["negative_ratio"]:.1%}' if result['negative_ratio'] is not None else '无数据'
            return self._result(f'共{result["total"]}条：正面{result["counts"]["正面"]}条、负面{result["counts"]["负面"]}条、中性{result["counts"]["中性"]}条。负面比例{ratio}，分母为全部评价（包含中性）。这是规则分析结果，可展开证据核对。',trace)
        query=text
        if re.search(r'它|这个|那|受理时间|需要什么材料',text) and len(text)<25 and self.last_topic:
            query=self.last_topic+' '+text
        result=self.execute_tool('search_knowledge',{'query':query})
        trace.append({'tool':'search_knowledge','arguments':{'query':query},'observation':result})
        hits=result.get('hits',[])
        if not hits:return self._result('当前教学知识库没有足够证据回答该问题。请说明具体校园事务；实时信息应查询学校正式系统。',trace,status='no_evidence')
        hit=hits[0];self.last_topic=hit['title']
        return self._result(f'{hit["text"]}\n来源：[{hit["id"]}] {hit["title"]}。',trace,[hit['id']])
