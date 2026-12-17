"""校园事务智能体：本地可运行的课程大作业界面。"""
import csv
import io
import json
from pathlib import Path
import streamlit as st
from campus_agent import CampusAgent,FeedbackAnalyzer,KnowledgeBase,TicketStore
from cloud_agent import CloudAgent

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='校园事务助手',page_icon='🏫',layout='wide')
st.markdown('''<style>
 .block-container{padding-top:2.2rem;max-width:1220px}
 h1{font-size:2.1rem !important} h2{font-size:1.4rem !important}
 [data-testid="stSidebar"]{background:#f0f4f8}
 .stButton button[kind="primary"]{background:#24645b;border-color:#24645b}
 footer{visibility:hidden}
 </style>''',unsafe_allow_html=True)

if 'core' not in st.session_state:
    st.session_state.core=CampusAgent()
    st.session_state.chat=[]
    st.session_state.last_trace=[]
    st.session_state.backend='本地模式'
core=st.session_state.core

st.sidebar.title('校园事务助手')
st.sidebar.caption('自然语言处理 · 课程大作业')
page=st.sidebar.radio('工作区',['办事问答','反馈分析','报修草稿','知识与测试'])
st.sidebar.divider()

st.sidebar.caption('知识库是自建教学演示资料。报修只保存到本机，不会发送到学校。')

def show_trace(trace):
    if trace:
        with st.expander('查看工具执行记录',expanded=True):
            for i,item in enumerate(trace,1):
                st.markdown(f'**{i}. {item.get("tool","工具")}**')
                st.json({'参数':item.get('arguments'), '返回结果':item.get('observation')},expanded=False)
    else:
        st.caption('本轮为澄清、确认或边界回复，没有调用查询工具。')

def run_chat(query,mode):
    answer=CloudAgent(core).ask(query) if mode=='云模型模式' else core.ask(query)
    st.session_state.chat.extend([{'role':'user','content':query},{'role':'assistant','content':answer['answer']}])
    st.session_state.last_trace=answer.get('trace',[])
    st.session_state.last_answer=answer

if page=='办事问答':
    st.title('办事问答')
    st.write('查询流程与所需材料，查看答案依据；也可以继续追问。')
    mode=st.radio('回答方式',['本地模式','云模型模式'],horizontal=True,
                  help='本地模式采用规则调度和检索，不消耗云额度。云模式使用真实tools协议，只开放查询与分析工具。')
    if mode!=st.session_state.backend:
        st.session_state.core=CampusAgent();core=st.session_state.core
        st.session_state.chat=[];st.session_state.last_trace=[]
        st.session_state.pop('last_answer',None)
        for key in ('draft_result','ticket_message','ticket_status'):st.session_state.pop(key,None)
        st.session_state.backend=mode
    c1,c2,c3=st.columns(3)
    suggestions=['宿舍水龙头漏水怎么报修？','校园卡丢了怎么办？','图书馆开放时间是什么？']
    picked=None
    for c,text in zip([c1,c2,c3],suggestions):
        if c.button(text,width='stretch'):picked=text
    if st.button('清空本次会话'):
        st.session_state.core=CampusAgent();core=st.session_state.core
        st.session_state.chat=[];st.session_state.last_trace=[]
        st.session_state.pop('last_answer',None)
        for key in ('draft_result','ticket_message','ticket_status'):st.session_state.pop(key,None)
    for m in st.session_state.chat:
        with st.chat_message(m['role']):st.write(m['content'])
    query=st.chat_input('输入校园办事问题，或继续追问')
    if query or picked:
        q=query or picked
        with st.chat_message('user'):st.write(q)
        with st.chat_message('assistant'):
            with st.spinner('正在检索并处理……'):run_chat(q,mode)
            st.write(st.session_state.chat[-1]['content'])
    show_trace(st.session_state.last_trace)
    if mode=='云模型模式':
        st.info('云模型回答请结合工具原文核对；未配置接口或调用失败时可直接切换本地模式。')

elif page=='反馈分析':
    st.title('反馈分析')
    st.write('粘贴多条反馈或上传含 text 列的CSV，生成逐条标签和统计结果。')
    st.caption('本地可解释规则分类，处理否定与转折；不是训练后的情感大模型。负面比例的分母包含中性反馈。')
    sample='图书馆很安静，座位充足。\n食堂排队太久，服务很差。\n宿舍已经修好了，效率很高。\n校园网经常断线，太失望了。\n图书馆并不拥挤，体验不错。\n今天提交了维修申请。'
    text=st.text_area('每行一条反馈',sample,height=190)
    upload=st.file_uploader('或者上传CSV（UTF-8，列名text，最大1MB）',type=['csv'],max_upload_size=1)
    if st.button('分析反馈',type='primary'):
        try:
            reviews=[line.strip() for line in text.splitlines() if line.strip()]
            if upload:
                if upload.size>1024*1024:raise ValueError('文件超过1MB。')
                data=upload.getvalue().decode('utf-8-sig')
                rows=list(csv.DictReader(io.StringIO(data)))
                if not rows or 'text' not in rows[0]:raise ValueError('CSV需要有text列，且至少包含一条记录。')
                reviews=[row['text'] for row in rows]
            if not reviews:raise ValueError('请至少提供一条反馈。')
            if len(reviews)>100:raise ValueError('单批最多100条反馈。')
            if any(len(r)>500 for r in reviews):raise ValueError('单条反馈不超过500字。')
            st.session_state.feedback=FeedbackAnalyzer().analyze(reviews)
        except (ValueError,UnicodeDecodeError,TypeError) as error:
            st.session_state.pop('feedback',None)
            st.error(str(error))
    if 'feedback' in st.session_state:
        result=st.session_state.feedback
        counts=result['counts'];total=result['total']
        a,b,c,d=st.columns(4)
        a.metric('有效反馈',total);b.metric('正面',counts.get('正面',0))
        c.metric('负面',counts.get('负面',0));d.metric('负面比例',f'{result["negative_ratio"]:.1%}')
        st.dataframe([{'反馈':x['text'],'情感':x['label'],'规则依据':str(x.get('evidence',''))} for x in result['items']],
                     hide_index=True,width='stretch')
        stream=io.StringIO();writer=csv.writer(stream);writer.writerow(['text','label','evidence'])
        for item in result['items']:
            safe=item['text']
            if safe[:1] in ('=','+','-','@'):safe="'"+safe
            writer.writerow([safe,item['label'],str(item.get('evidence',''))])
        st.download_button('下载分类结果CSV',stream.getvalue().encode('utf-8-sig'),'校园反馈分析.csv','text/csv')
        st.download_button('下载完整分析JSON',json.dumps(result,ensure_ascii=False,indent=2),'校园反馈分析.json','application/json')

elif page=='报修草稿':
    st.title('报修草稿与历史记录')
    st.write('先生成草稿，核对后再确认保存。所有记录仅保存在本机。')
    with st.form('ticket_form'):
        category=st.selectbox('事务类别',['宿舍报修','网络故障','公共设施','其他'])
        location=st.text_input('地点','宿舍A栋301')
        problem=st.text_area('问题描述','洗手间水龙头持续漏水，需要维修。',height=95)
        draft=st.form_submit_button('生成待确认草稿',type='primary')
    if draft:
        draft_result=core.execute_tool('draft_ticket',{'location':location,'problem':problem,'category':category})
        if 'error' in draft_result:
            core.ask('取消')
            st.session_state.draft_result=None
            st.error(draft_result['error'])
        else:
            st.session_state.draft_result=draft_result
        st.session_state.ticket_message=''
    if st.session_state.get('draft_result'):
        st.subheader('待确认内容')
        st.json(st.session_state.draft_result)
        a,b=st.columns(2)
        if a.button('确认保存到本机',type='primary'):
            result=core.ask('确认保存')
            st.session_state.ticket_message=result['answer']
            st.session_state.ticket_status=result['status']
            if result['status']=='saved':
                core.ask('导出工单')
                st.session_state.draft_result=None
            st.rerun()
        if b.button('取消草稿'):
            core.ask('取消')
            st.session_state.draft_result=None
            st.session_state.ticket_message='草稿已取消，没有写入记录。'
            st.rerun()
    if st.session_state.get('ticket_message'):
        if st.session_state.get('ticket_status') in ('saved',None):st.success(st.session_state.ticket_message)
        else:st.warning(st.session_state.ticket_message)
    st.subheader('本地已保存记录')
    tickets=core.store.list_tickets()
    if tickets:
        st.dataframe(tickets,hide_index=True,width='stretch')
        st.download_button('下载历史记录JSON',json.dumps(tickets,ensure_ascii=False,indent=2),'校园事务记录.json','application/json')
        valid_ids={row['id'] for row in tickets}
        paths=[p for p in sorted((ROOT/'exports').glob('*.md')) if p.stem in valid_ids] if (ROOT/'exports').exists() else []
        for path in paths[-5:]:
            st.download_button(f'下载 {path.name}',path.read_bytes(),path.name,'text/markdown',key=str(path))
    else:st.caption('暂无已保存记录。生成草稿不会立即入库。')

else:
    st.title('知识库与测试记录')
    knowledge=KnowledgeBase()
    st.write(f'自建教学知识库共 {len(knowledge.records)} 条；所有学校规定均为演示资料。')
    for row in knowledge.records:
        with st.expander(f"{row['id']} · {row['title']}"):
            st.write(row.get('text',row.get('content','')))
    path=ROOT/'results/evaluation.json'
    if path.exists():
        st.subheader('固定测试集的真实运行结果')
        st.caption('自建小规模测试，不能推断真实校园用户中的总体准确率。详细划分、逐条结果与失败案例随源码保存。')
        st.json(json.loads(path.read_text(encoding='utf-8')),expanded=False)
    st.write('程序提供规则调度与可选云模型调度；两者的实现和测试范围分别报告。')

