"""Independent black-box checks; never sends a cloud request or reads benchmark answers."""
from __future__ import annotations
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from campus_agent import CampusAgent,FeedbackAnalyzer,KnowledgeBase,TicketStore
from cloud_agent import CloudAgent
import cloud_agent


def main():
    result_dir=ROOT/'results'
    result_dir.mkdir(exist_ok=True)
    checks=[]

    def run(name,fn):
        try:
            evidence=fn()
            checks.append({'name':name,'passed':True,'evidence':evidence})
        except Exception as exc:
            checks.append({'name':name,'passed':False,'error_type':type(exc).__name__,'evidence':str(exc)[:240]})

    def require(condition,evidence):
        assert condition,evidence
        return evidence

    def raises_valueerror(fn):
        try:fn()
        except ValueError:return 'ValueError caught as expected'
        raise AssertionError('Expected ValueError did not occur')

    with tempfile.TemporaryDirectory(prefix='independent_',dir=result_dir) as tmp:
        tmp=Path(tmp)
        kb=KnowledgeBase();analyzer=FeedbackAnalyzer()
        run('knowledge_contains_12_unique_ids',lambda:require(len(kb.records)==12 and len({r['id'] for r in kb.records})==12,'12 unique knowledge IDs'))
        run('retrieval_empty_input',lambda:require(kb.search('')==[],'empty query returned no hit'))
        run('retrieval_bad_type',lambda:require(kb.search(123)==[],'non-string query returned no hit'))
        run('retrieval_reject_bool_topk',lambda:require(kb.search('图书馆',True)==[],'bool is not accepted as integer top_k'))
        run('retrieval_outside_domain',lambda:require(kb.search('今天的股票价格是什么？')==[],'financial query has no fabricated campus evidence'))
        run('retrieval_score_bounds',lambda:require(all(0<=r['score']<=1.000001 for r in kb.search('宿舍水龙头漏水怎么报修？')),'cosine scores in [0,1]'))
        run('feedback_empty_no_division_by_zero',lambda:require(analyzer.analyze([])['negative_ratio'] is None,'empty denominator returns null'))
        run('feedback_bad_collection_type',lambda:raises_valueerror(lambda:analyzer.analyze('不是列表')))
        run('feedback_blank_item_rejected',lambda:raises_valueerror(lambda:analyzer.analyze([' '])) )
        run('feedback_too_long_rejected',lambda:raises_valueerror(lambda:analyzer.analyze(['字'*1001])))
        run('feedback_counts_include_neutral_denominator',lambda:require(
            (lambda x:x['total']==3 and sum(x['counts'].values())==3 and x['negative_ratio']==x['counts']['负面']/3)(
                analyzer.analyze(['很满意','太失望了','今天提交申请'])),
            'all three items, including neutral, contribute to denominator'))

        agent=CampusAgent(tmp/'flow.sqlite3')
        run('unknown_tool_not_executed',lambda:require('error' in agent.execute_tool('delete_database',{}),'unknown name rejected'))
        run('malformed_tool_json_rejected',lambda:require('error' in agent.execute_tool('search_knowledge','{'),'malformed JSON rejected'))
        run('extra_tool_field_rejected',lambda:require('error' in agent.execute_tool('search_knowledge',{'query':'校园卡','extra':1}),'additional field rejected'))
        run('bad_tool_query_type_rejected',lambda:require('error' in agent.execute_tool('search_knowledge',{'query':False}),'bool query rejected'))
        run('draft_not_saved_without_confirmation',lambda:require(
            (agent.execute_tool('draft_ticket',{'category':'水电设施','location':'测试楼201','problem':'水龙头漏水'})['saved'] is False)
            and len(agent.store.list_tickets())==0,'draft preview left database empty'))
        run('confirmation_saves_exactly_once',lambda:require(agent.ask('确认保存')['status']=='saved' and len(agent.store.list_tickets())==1,'confirmation created one row'))
        run('repeat_confirmation_no_duplicate',lambda:require(agent.ask('确认保存')['status']=='no_pending' and len(agent.store.list_tickets())==1,'second confirmation did not insert a row'))
        saved=agent.store.list_tickets()[0]
        run('saved_status_is_local_only',lambda:require('未向学校发送' in saved['status'],'stored status explicitly says not sent'))

        def export_check():
            result=agent.store.export(saved['id'],tmp/'exports')
            md=Path(result['markdown']);js=Path(result['json'])
            row=json.loads(js.read_text(encoding='utf-8'))
            return require(md.exists() and row['id']==saved['id'] and '教学演示' in md.read_text(encoding='utf-8'),'real Markdown and JSON files agree with database row')
        run('export_creates_real_readable_files',export_check)

        fresh=CampusAgent(tmp/'cancel.sqlite3')
        fresh.ask('我要报修')
        run('missing_fields_not_saved',lambda:require(fresh.ask('确认保存')['status']=='needs_info' and not fresh.store.list_tickets(),'incomplete draft remains unsaved'))
        run('cancel_prevents_later_confirmation',lambda:require(fresh.ask('取消')['status']=='cancelled' and fresh.ask('确认保存')['status']=='no_pending' and not fresh.store.list_tickets(),'cancel cleared pending state without inserting'))

        sql=CampusAgent(tmp/'sql.sqlite3')
        payload="水龙头漏水'); DROP TABLE tickets; --"
        def sql_check():
            sql.execute_tool('draft_ticket',{'category':'水电设施','location':'测试楼202','problem':payload})
            sql.ask('确认保存')
            rows=sql.store.list_tickets()
            return require(len(rows)==1 and rows[0]['problem']==payload,'SQL-like text stored literally; table remains readable')
        run('sql_payload_is_literal_data',sql_check)

        def session_check():
            a=CampusAgent(tmp/'session.sqlite3');b=CampusAgent(tmp/'session.sqlite3')
            a.ask('我要报修')
            a.ask('图书馆开放时间是什么？')
            return require(b.state['pending'] is None and b.state['last_topic'] is None and b.state['turns']==0,'second agent starts without first agent conversation state')
        run('conversation_state_not_shared_between_instances',session_check)
        run('known_answer_has_real_source_id',lambda:require(
            (lambda x:bool(x['citations']) and all(k in {r['id'] for r in kb.records} for k in x['citations']))(
                CampusAgent(tmp/'cite.sqlite3').ask('校园卡丢了怎么办？')),
            'answer cites an existing knowledge ID'))

        no_config=tmp/'empty.env';no_config.write_text('',encoding='utf-8')
        def cloud_config_check():
            with patch.dict(os.environ,{},clear=True),patch('openai.OpenAI',side_effect=AssertionError('network client must not be constructed')):
                response=CloudAgent(CampusAgent(tmp/'cloud.sqlite3'),no_config).ask('校园卡丢了怎么办？')
            return require(response['status']=='config_missing' and not response['trace'],'missing configuration clearly reported without network client')
        run('cloud_missing_config_not_success',cloud_config_check)

        fake=tmp/'fake.env'
        fake.write_text('API_KEY=TEST_PLACEHOLDER\nAPI_BASE_URL=https://invalid.example/v1\nAPI_MODEL=test-model\n',encoding='utf-8')
        def fake_response(message):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(model_dump=lambda **kw:message))],usage=None)
        def cloud_no_tool_check():
            client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw:fake_response({'role':'assistant','content':'未使用工具的测试回复'}))))
            with patch.dict(os.environ,{},clear=True),patch('openai.OpenAI',return_value=client),patch.object(cloud_agent,'ROOT',tmp/'mock_no_tool'):
                response=CloudAgent(CampusAgent(tmp/'no_tool.sqlite3'),fake).ask('测试未调用工具')
            return require(response['status']=='no_evidence','mock response without tool is labeled no_evidence; no real API request')
        run('cloud_no_tool_not_grounded_success',cloud_no_tool_check)

        def cloud_error_tool_check():
            messages=iter([
                {'role':'assistant','tool_calls':[{'id':'mock-call','type':'function','function':{'name':'analyze_feedback','arguments':'{"reviews":[""]}'}}]},
                {'role':'assistant','content':'模拟模型忽视工具错误后的回答'}])
            client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw:fake_response(next(messages)))))
            with patch.dict(os.environ,{},clear=True),patch('openai.OpenAI',return_value=client),patch.object(cloud_agent,'ROOT',tmp/'mock_error_tool'):
                response=CloudAgent(CampusAgent(tmp/'bad_tool.sqlite3'),fake).ask('测试错误参数工具')
            return require(response['status']!='ok',f"mock error tool status={response['status']}; must not claim grounded success")
        run('cloud_failed_tool_not_grounded_success',cloud_error_tool_check)

    result={'type':'independent_black_box_regression','scope':'自定义功能与边界用例；不读取冻结评测答案；云协议只使用明确标注的mock，无真实网络调用',
            'total':len(checks),'passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks),
            'checks':checks}
    (result_dir/'independent_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'total':result['total'],'passed':result['passed'],'failed':result['failed']},ensure_ascii=False))
    return 0 if result['failed']==0 else 1


if __name__=='__main__':raise SystemExit(main())
