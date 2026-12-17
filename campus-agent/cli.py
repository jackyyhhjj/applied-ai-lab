"""交互式本地终端入口；结果写入本项目自己的数据库。"""
from campus_agent import CampusAgent
import json

def main():
    agent=CampusAgent()
    print('校园事务智能体（教学演示，本地规则模式）。输入退出结束。')
    print('知识库为虚构资料；报修保存的是本地草稿，不会向学校发送。')
    while True:
        try:text=input('\n你：').strip()
        except (EOFError,KeyboardInterrupt):break
        if text in ('退出','exit','quit'):break
        result=agent.ask(text)
        print('助手：'+result['answer'])
        if result['trace']:print('动作：'+json.dumps(result['trace'],ensure_ascii=False,indent=2))
if __name__=='__main__':main()
