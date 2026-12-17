"""验证保存后的LoRA适配器可独立重新加载，并演示校园评价推理。"""
import importlib
import json
import torch
from pathlib import Path
from transformers import AutoTokenizer

lab = importlib.import_module('02_lora_training')
root = Path(__file__).resolve().parent
tokenizer = AutoTokenizer.from_pretrained(lab.BASE)
tokenizer.pad_token = tokenizer.eos_token
reviews = ['图书馆很安静，座位也充足。', '食堂排队太久，饭菜也凉了，太失望了。']
records = []
for name in ['sft_adapter', 'dpo_adapter']:
    model = lab.load_model(root/name)
    model.eval()
    for text in reviews:
        row = dict(instruction='判断以下评论的情感，只输出正面或负面。', input=text)
        inputs = tokenizer(lab.prompt(row),return_tensors='pt').to(lab.DEVICE)
        with torch.inference_mode():
            output = model.generate(**inputs,max_new_tokens=8,do_sample=False,
                                    pad_token_id=tokenizer.pad_token_id)
        answer = tokenizer.decode(output[0,inputs.input_ids.shape[1]:],skip_special_tokens=True)
        records.append(dict(adapter=name,input=text,output=answer))
        print(name, text, '=>', answer.strip(), flush=True)
    del model
    torch.cuda.empty_cache()
(root/'results'/'适配器重载验证.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
