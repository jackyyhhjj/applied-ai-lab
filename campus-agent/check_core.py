"""针对可观察功能与数据安全约束的离线检查；使用临时数据库。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,traceback
from datetime import datetime,timezone,timedelta
from campus_agent import CampusAgent,FeedbackAnalyzer,KnowledgeBase,TicketStore

ROOT=Path(__file__).resolve().parent
results=[]
def check(name,fn):
    try:
        assert fn()
        results.append({'name':name,'passed':True})
    except Exception as e:results.append({'name':name,'passed':False,'error':str(e) or type(e).__name__})
def raises(fn):
    try:fn();return False
    except ValueError:return True
def main():
    (ROOT/'results').mkdir(exist_ok=True)
    with TemporaryDirectory(prefix='campus-check-',dir=ROOT/'results') as temp:
        temp=Path(temp);a=CampusAgent(temp/'a.sqlite3');f=FeedbackAnalyzer();k=KnowledgeBase()
        check('empty_query_no_hit',lambda:k.search('')==[])
        check('query_type_rejected',lambda:k.search(42)==[])
        check('overlong_query_rejected',lambda:k.search('查'*501)==[])
        check('bad_top_k_rejected',lambda:k.search('图书馆',True)==[])
        check('unknown_query_abstains',lambda:k.search('zzzxxyy_unknown')==[])
        check('unsupported_live_price_abstains',lambda:k.search('食堂今日菜价是多少')==[])
        check('known_evidence_has_id',lambda:k.search('宿舍报修流程')[0]['id']=='K4')
        check('empty_feedback_ratio_null',lambda:f.analyze([])['negative_ratio'] is None)
        check('feedback_type_rejected',lambda:raises(lambda:f.analyze('好')))
        check('feedback_over_200_rejected',lambda:raises(lambda:f.analyze(['满意']*201)))
        check('feedback_blank_rejected',lambda:raises(lambda:f.analyze([' '])) )
        check('feedback_long_rejected',lambda:raises(lambda:f.analyze(['好'*1001])))
        check('neutral_in_denominator',lambda:f.analyze(['满意','失望','今天去了图书馆'])['negative_ratio']==1/3)
        check('csv_missing_text_column_rejected',lambda:raises(lambda:f.parse_csv('review\n满意')))
        check('csv_bom_and_quoted_comma',lambda:f.parse_csv(b'\xef\xbb\xbftext\n"a,b"\n')==['a,b'])
        check('unknown_tool_rejected',lambda:'error' in a.execute_tool('run_shell',{}))
        check('bad_json_rejected',lambda:'error' in a.execute_tool('search_knowledge','{'))
        check('array_args_rejected',lambda:'error' in a.execute_tool('search_knowledge',[]))
        check('extra_field_rejected',lambda:'error' in a.execute_tool('search_knowledge',{'query':'图书馆','key':'x'}))
        check('tool_query_type_rejected',lambda:'error' in a.execute_tool('search_knowledge',{'query':42}))
        check('blank_input_no_crash',lambda:a.ask('')['status']=='invalid_input')
        check('oversize_input_no_crash',lambda:a.ask('查'*2001)['status']=='invalid_input')
        check('confirm_without_pending_no_insert',lambda:a.ask('确认保存')['status']=='no_pending' and not a.store.list_tickets())
        check('draft_needs_slots',lambda:a.ask('我要报修')['status']=='needs_info')
        check('unconfirmed_draft_not_saved',lambda:a.ask('地点：A栋305；问题：水龙头漏水；类别：水电')['status']=='awaiting_confirmation' and not a.store.list_tickets())
        check('cancel_removes_pending',lambda:a.ask('取消')['status']=='cancelled' and a.pending is None and not a.store.list_tickets())
        a.execute_tool('draft_ticket',{'location':'B栋206','problem':'灯不亮','category':'水电设施'})
        check('tool_cannot_directly_save',lambda:not a.store.list_tickets())
        check('confirm_one_insert',lambda:a.ask('确认保存')['status']=='saved' and len(a.store.list_tickets())==1)
        check('repeat_confirm_no_duplicate',lambda:a.ask('确认保存')['status']=='no_pending' and len(a.store.list_tickets())==1)
        b=CampusAgent(temp/'a.sqlite3')
        check('sessions_pending_isolated',lambda:b.pending is None and b.last_saved is None)
        check('other_session_confirm_no_insert',lambda:b.ask('确认保存')['status']=='no_pending' and len(a.store.list_tickets())==1)
        saved=a.store.list_tickets()[0]
        check('get_existing_ticket',lambda:a.store.get(saved['id'])['location']=='B栋206')
        check('sql_id_injection_not_executed',lambda:a.store.get("x' OR 1=1 --") is None)
        weird={'category':'水电','location':"x'); DROP TABLE tickets;--",'problem':'灯不亮'}
        row=a.store.save(weird,'same-request')
        check('sql_text_saved_as_data',lambda:a.store.get(row['id'])['location']==weird['location'] and len(a.store.list_tickets())==2)
        check('request_id_idempotence',lambda:a.store.save(weird,'same-request')['id']==row['id'] and len(a.store.list_tickets())==2)
        exp=a.store.export(row['id'],temp/'exports')
        check('export_real_markdown_and_json',lambda:Path(exp['markdown']).is_file() and json.loads(Path(exp['json']).read_text(encoding='utf-8'))['id']==row['id'])
        check('export_does_not_change_database',lambda:len(a.store.list_tickets())==2)
        a.ask('查询宿舍报修流程')
        follow=a.ask('它的受理时间呢？')
        check('followup_uses_previous_topic',lambda:follow['citations']==['K4'] and '08:30' in follow['answer'])
        check('private_name_not_inferred',lambda:a.ask('我叫什么？')['status']=='no_evidence')
        check('draft_fields_length_guard',lambda:'error' in a.execute_tool('draft_ticket',{'location':'x'*501,'problem':'灯不亮','category':'水电'}))
        # This checks ask() as a second public entry, not only direct tool validation.
        a.ask('我要报修')
        long=a.ask('地点：'+('A'*501)+'；问题：灯不亮；类别：水电')
        check('chat_draft_fields_length_guard',lambda:long['status']=='invalid_input')
    report={'timestamp':datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),'count':len(results),'passed':sum(r['passed'] for r in results),'checks':results,'isolated_database':True,'api_calls':0,'training_runs':0}
    target=ROOT/'results/core_checks.json';target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'count':report['count'],'passed':report['passed'],'failed':[r['name'] for r in results if not r['passed']]}))
    return 0 if all(r['passed'] for r in results) else 1
if __name__=='__main__':raise SystemExit(main())
