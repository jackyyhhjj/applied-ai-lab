"""Qwen2.5-0.5B LoRA SFT、固定测试集评测和小规模真实DPO。"""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent
os.environ['HF_HOME'] = str(ROOT.parent/'models'/'hf-cache')
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
import argparse
import json
import math
import random
import time
from datetime import datetime
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader
from transformers import AutoTokenizer, AutoModelForCausalLM, set_seed
from peft import LoraConfig, get_peft_model, PeftModel

RESULTS = ROOT/'results'
RESULTS.mkdir(exist_ok=True)
BASE = os.environ.get('QWEN_MODEL', 'Qwen/Qwen2.5-0.5B')
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
DTYPE = torch.bfloat16 if DEVICE == 'cuda' else torch.float32
SEED, MAX_LENGTH = 42, 192


def load_rows(split):
    return [json.loads(line) for line in (ROOT/'data'/f'{split}.jsonl').read_text(encoding='utf-8').splitlines()]


def prompt(row):
    return f"任务：{row['instruction']}\n评论：{row['input'][:300]}\n答案："


def load_model(adapter=None, trainable=False):
    model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=DTYPE,
                                                attn_implementation='sdpa').to(DEVICE)
    if adapter:
        model = PeftModel.from_pretrained(model, adapter, is_trainable=trainable)
    return model


def encode(tokenizer, row, answer=None):
    prefix = tokenizer(prompt(row), add_special_tokens=False, truncation=True,
                       max_length=MAX_LENGTH-12)['input_ids']
    suffix = tokenizer(answer if answer is not None else row['output'],
                       add_special_tokens=False)['input_ids'] + [tokenizer.eos_token_id]
    return {'input_ids': prefix+suffix, 'labels': [-100]*len(prefix)+suffix}


def collate(items, tokenizer):
    length = max(len(row['input_ids']) for row in items)
    return {key:torch.tensor([row[key]+([tokenizer.pad_token_id] if key=='input_ids'
                        else [-100])*(length-len(row[key])) for row in items], device=DEVICE)
            for key in ['input_ids','labels']} | {
        'attention_mask':torch.tensor([[1]*len(row['input_ids'])+[0]*(length-len(row['input_ids']))
                                        for row in items], device=DEVICE)}


def evaluate(model, tokenizer, rows, name):
    model.eval()
    predictions = []
    tokenizer.padding_side = 'left'
    for start in range(0,len(rows),8):
        group = rows[start:start+8]
        batch = tokenizer([prompt(r) for r in group], padding=True, truncation=True,
                          max_length=MAX_LENGTH-12, return_tensors='pt').to(DEVICE)
        with torch.inference_mode():
            outputs = model.generate(**batch, max_new_tokens=8, do_sample=False,
                                     pad_token_id=tokenizer.pad_token_id)
        answers = tokenizer.batch_decode(outputs[:,batch.input_ids.shape[1]:],skip_special_tokens=True)
        for row, answer in zip(group, answers):
            cleaned = answer.strip()
            label = 1 if cleaned.startswith('正面') else 0 if cleaned.startswith('负面') else -1
            predictions.append(dict(text=row['input'], gold=row['label'], output=answer,
                                    prediction=label, correct=label==row['label'],
                                    strict_format=cleaned in ['正面','负面']))
        print(f'{name}评测：{min(start+8,len(rows))}/{len(rows)}',flush=True)
    tokenizer.padding_side = 'right'
    metric = dict(model=name, count=len(rows),
                  correct=sum(r['correct'] for r in predictions),
                  accuracy=sum(r['correct'] for r in predictions)/len(rows),
                  invalid=sum(r['prediction']==-1 for r in predictions),
                  strict_format_rate=sum(r['strict_format'] for r in predictions)/len(rows))
    (RESULTS/f'{name}_predictions.json').write_text(json.dumps(predictions,ensure_ascii=False,indent=2),encoding='utf-8')
    print(name, json.dumps(metric,ensure_ascii=False),flush=True)
    return metric


def train_sft(model, tokenizer, rows):
    config = LoraConfig(task_type='CAUSAL_LM',r=16,lora_alpha=32,lora_dropout=0.05,
                        target_modules=['q_proj','v_proj'],bias='none')
    model = get_peft_model(model, config)
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f'LoRA可训练参数：{trainable:,}/{total:,}，比例{trainable/total:.4%}',flush=True)
    encoded = [encode(tokenizer,r) for r in rows]
    loader = DataLoader(encoded,batch_size=4,shuffle=True,
                        generator=torch.Generator().manual_seed(SEED),
                        collate_fn=lambda items:collate(items,tokenizer))
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),lr=3e-4)
    logs, update = [], 0
    start = time.monotonic()
    model.train()
    optimizer.zero_grad()
    for epoch in range(3):
        running = []
        for step,batch in enumerate(loader):
            loss = model(**batch).loss
            (loss/4).backward()
            running.append(loss.item())
            if (step+1)%4==0:
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.0)
                optimizer.step(); optimizer.zero_grad(); update+=1
                record = dict(epoch=epoch+1,update=update,loss=sum(running)/len(running))
                logs.append(record); running=[]
                if update%8==0:
                    print(f'SFT epoch={epoch+1} step={update}/96 loss={record["loss"]:.4f}',flush=True)
    adapter = ROOT/'sft_adapter'
    model.save_pretrained(adapter)
    tokenizer.save_pretrained(adapter)
    model.gradient_checkpointing_disable()
    model.config.use_cache = True
    meta = dict(trainable=trainable,total=total,ratio=trainable/total,epochs=3,
                batch_size=4,gradient_accumulation=4,learning_rate=3e-4,
                steps=update,max_length=MAX_LENGTH,elapsed_seconds=time.monotonic()-start,logs=logs)
    (RESULTS/'sft_training.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    return model,meta


def completion_logp(model, batch):
    logits = model(input_ids=batch['input_ids'],attention_mask=batch['attention_mask']).logits[:,:-1]
    labels = batch['labels'][:,1:]
    mask = labels.ne(-100)
    selected = logits.float().log_softmax(-1).gather(-1,labels.masked_fill(~mask,0).unsqueeze(-1)).squeeze(-1)
    return (selected*mask).sum(-1)


def train_dpo(model, tokenizer, rows):
    # 偏好对只取自训练划分，不接触测试标签；参考模型为本次SFT模型。
    pairs = rows[:32]
    items = []
    for row in pairs:
        items += [encode(tokenizer,row),encode(tokenizer,row,'负面' if row['label'] else '正面')]
    model.eval()
    refs = []
    with torch.no_grad():
        for i in range(0,len(items),4):
            refs.extend(completion_logp(model,collate(items[i:i+4],tokenizer)).cpu().tolist())
    reference = torch.tensor(refs,device=DEVICE).reshape(-1,2)
    initial_rate = (reference[:,0]>reference[:,1]).float().mean().item()
    print(f'DPO偏好对：32组；SFT参考模型偏好正确率={initial_rate:.2%}',flush=True)
    model.config.use_cache=False
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model.train()
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),lr=5e-5)
    losses=[]
    beta=0.2
    for epoch in range(2):
        for pair_start in range(0,len(pairs),2):
            batch=collate(items[2*pair_start:2*(pair_start+2)],tokenizer)
            scores=completion_logp(model,batch).reshape(-1,2)
            ref=reference[pair_start:pair_start+2]
            margin=(scores[:,0]-scores[:,1])-(ref[:,0]-ref[:,1])
            loss=-F.logsigmoid(beta*margin).mean()
            optimizer.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.0)
            optimizer.step(); losses.append(loss.item())
        print(f'DPO epoch={epoch+1} mean_loss={sum(losses[-16:])/16:.4f}',flush=True)
    model.save_pretrained(ROOT/'dpo_adapter')
    tokenizer.save_pretrained(ROOT/'dpo_adapter')
    model.gradient_checkpointing_disable(); model.config.use_cache=True; model.eval()
    final=[]
    with torch.no_grad():
        for i in range(0,len(items),4):
            final.extend(completion_logp(model,collate(items[i:i+4],tokenizer)).cpu().tolist())
    scores=torch.tensor(final).reshape(-1,2)
    meta=dict(pairs=32,epochs=2,beta=beta,learning_rate=5e-5,losses=losses,
              reference='本次SFT检查点的固定完成序列log-probability',
              initial_train_preference_rate=initial_rate,
              final_train_preference_rate=(scores[:,0]>scores[:,1]).float().mean().item())
    (RESULTS/'dpo_training.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'data'/'preference_pairs.jsonl').write_text('\n'.join(json.dumps(
        dict(prompt=prompt(r),chosen=r['output'],rejected='负面' if r['label'] else '正面'),
        ensure_ascii=False) for r in pairs),encoding='utf-8')
    return model,meta


def main():
    set_seed(SEED); torch.set_num_threads(4)
    print('时间：',datetime.now().astimezone().isoformat(),flush=True)
    print('设备：',DEVICE,torch.cuda.get_device_name(0) if DEVICE=='cuda' else '',flush=True)
    train,test=load_rows('train'),load_rows('test')
    assert not ({r['text_sha256'] for r in train}&{r['text_sha256'] for r in test})
    tokenizer=AutoTokenizer.from_pretrained(BASE)
    tokenizer.pad_token=tokenizer.eos_token
    model=load_model()
    metrics=[evaluate(model,tokenizer,test,'base')]
    model,sft=train_sft(model,tokenizer,train)
    metrics.append(evaluate(model,tokenizer,test,'sft'))
    model,dpo=train_dpo(model,tokenizer,train)
    metrics.append(evaluate(model,tokenizer,test,'dpo'))
    summary=dict(base_model='Qwen/Qwen2.5-0.5B',device=DEVICE,seed=SEED,
                 test_size=len(test),metrics=metrics,sft=sft,dpo=dpo,
                 evaluation_rule='贪心生成最多8token；去空白后以正面/负面开头解析；其他算错。',
                 test_note='固定分层100条子集；不是完整测试集或校园数据集准确率。')
    (RESULTS/'实验三汇总.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    output=['模型                正确/总数       准确率       严格格式率']
    for m in metrics:
        output.append(f'{m["model"]:18s} {m["correct"]:3d}/{m["count"]}          {m["accuracy"]:.2%}       {m["strict_format_rate"]:.2%}')
    output += [f'LoRA参数比例：{sft["ratio"]:.4%}',f'SFT训练更新：{sft["steps"]}步',
               f'DPO偏好对：{dpo["pairs"]}，训练偏好正确率：{dpo["initial_train_preference_rate"]:.2%} → {dpo["final_train_preference_rate"]:.2%}',
               summary['test_note']]
    (ROOT/'实验三运行结果.txt').write_text('\n'.join(output),encoding='utf-8-sig')
    print('\n'+'\n'.join(output),flush=True)


if __name__=='__main__':
    main()
