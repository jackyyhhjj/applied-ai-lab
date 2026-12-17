"""下载真实ChnSentiCorp，固定种子分层抽样，构造指令三元组。"""
import hashlib
import json
import random
from pathlib import Path
from urllib.request import urlopen, Request
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
INSTRUCTION = '判断以下评论的情感，只输出正面或负面。'


def read_url(url):
    with urlopen(Request(url, headers={'User-Agent': 'NLP-course/1.0'}), timeout=90) as r:
        return r.read()


def digest(text):
    return hashlib.sha256(''.join(text.split()).encode()).hexdigest()


def balanced(rows, n, excluded=None):
    excluded = set(excluded or [])
    rows = list(rows)
    random.Random(42).shuffle(rows)
    selected = []
    counts = {0: 0, 1: 0}
    for row in rows:
        fingerprint = digest(row['text'])
        label = int(row['label'])
        if fingerprint not in excluded and counts[label] < n//2:
            selected.append(dict(instruction=INSTRUCTION, input=row['text'],
                                 output='正面' if label else '负面', label=label,
                                 text_sha256=fingerprint))
            excluded.add(fingerprint)
            counts[label] += 1
        if len(selected) == n:
            break
    assert len(selected) == n
    return selected


def main():
    DATA.mkdir(exist_ok=True)
    repo = 'lansinuote/ChnSentiCorp'
    meta = json.loads(read_url('https://huggingface.co/api/datasets/'+repo))
    commit = meta['sha']
    tree = json.loads(read_url(f'https://huggingface.co/api/datasets/{repo}/tree/{commit}?recursive=true'))
    splits, files = {}, []
    for split in ['train', 'validation', 'test']:
        entry = next(x for x in tree if x['path'].startswith('data/'+split+'-'))
        target = DATA / Path(entry['path']).name
        url = f'https://huggingface.co/datasets/{repo}/resolve/{commit}/{entry["path"]}'
        if not target.exists():
            target.write_bytes(read_url(url))
        splits[split] = pq.read_table(target).to_pylist()
        files.append(dict(split=split, url=url, sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                          original_rows=len(splits[split])))
    test = balanced(splits['test'], 100)
    validation = balanced(splits['validation'], 64, [r['text_sha256'] for r in test])
    train = balanced(splits['train'], 512, [r['text_sha256'] for r in test+validation])
    for split, rows in [('train', train), ('validation', validation), ('test', test)]:
        (DATA / f'{split}.jsonl').write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows)+'\n', encoding='utf-8')
    manifest = dict(dataset=repo, revision=commit, seed=42, files=files,
                    sample_counts={'train':512,'validation':64,'test':100},
                    text_overlap_train_test=0,
                    evaluation_note='固定100条测试子集；不代表全量测试集成绩。')
    (DATA/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print('数据集：', repo)
    print('原始划分：', {k:len(v) for k,v in splits.items()})
    print('实验子集：训练512，验证64，测试100；每组正负各半。')
    print('随机种子：42；训练与测试按规范化文本去重，交集为0。')
    print('三元组示例：', json.dumps(train[0],ensure_ascii=False))


if __name__ == '__main__':
    main()
