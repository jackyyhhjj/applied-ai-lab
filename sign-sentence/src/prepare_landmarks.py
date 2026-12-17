import argparse
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
import yaml

from config import load_config
from landmarks import holistic_result_to_vector, normalize_sequence, resample_sequence


def resolve_corpus_path(corpus_root, relative_path):
    rel = Path(str(relative_path).replace('\\', '/'))
    parts = rel.parts
    if parts and parts[0] == 'ISL_CSLRT_Corpus':
        rel = Path(*parts[1:])
    return corpus_root / rel


def extract_video(video_path, sequence_length):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError('Could not open video: {}'.format(video_path))

    vectors = []
    mp_holistic = mp.solutions.holistic
    with mp_holistic.Holistic(
        static_image_mode=False,
        model_complexity=1,
        smooth_landmarks=True,
        enable_segmentation=False,
        refine_face_landmarks=False,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    ) as holistic:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = holistic.process(rgb)
            vectors.append(holistic_result_to_vector(result))

    cap.release()
    sequence = resample_sequence(vectors, sequence_length)
    return normalize_sequence(sequence)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=None)
    parser.add_argument('--mode', choices=['subset', 'full'], default='full')
    args = parser.parse_args()

    cfg = load_config()
    corpus_root = Path(cfg['paths']['corpus_root']).resolve()
    out_dir = Path(cfg['paths']['processed_dir']) / 'landmarks'
    out_dir.mkdir(parents=True, exist_ok=True)

    details_path = corpus_root / 'corpus_csv_files' / 'ISL_CSLRT_Corpus details.xlsx'
    details = pd.read_excel(details_path)
    if args.mode == 'subset':
        selected = list(cfg['data']['selected_sentences'])
    else:
        selected = sorted(details['Sentences'].dropna().astype(str).unique().tolist())

    labels = {sentence: idx for idx, sentence in enumerate(selected)}
    translations = cfg['data']['chinese_translations']
    sequence_length = int(cfg['data']['sequence_length'])

    filtered = details[details['Sentences'].isin(set(selected))].copy()
    if args.limit is not None:
        filtered = filtered.head(args.limit)
    total = len(filtered)
    print('开始预处理：共 {} 个视频，{} 个句子。'.format(total, len(selected)))

    rows = []
    for i, row in filtered.reset_index(drop=True).iterrows():
        sentence = str(row['Sentences'])
        video_path = resolve_corpus_path(corpus_root, row['File location'])
        print('[{}/{}] 正在提取 {} | {}'.format(i + 1, total, sentence, video_path), flush=True)
        safe_name = '{}_{:04d}.npy'.format(labels[sentence], i)
        out_path = out_dir / safe_name
        if not out_path.exists():
            try:
                seq = extract_video(video_path, sequence_length)
                np.save(out_path, seq.astype(np.float32))
            except Exception as exc:
                print('跳过 {}：{}'.format(video_path, exc))
                continue
        rows.append(
            {
                'path': str(out_path).replace('\\', '/'),
                'label': labels[sentence],
                'sentence_en': sentence,
                'sentence_zh': translations.get(sentence, sentence),
                'video_path': str(video_path).replace('\\', '/'),
            }
        )
        print('[{}/{}] 已保存 {}'.format(i + 1, total, out_path), flush=True)

    manifest = pd.DataFrame(rows)
    manifest_path = Path(cfg['paths']['processed_dir']) / 'manifest.csv'
    manifest.to_csv(manifest_path, index=False, encoding='utf-8-sig')

    label_data = {
        'labels': [
            {
                'id': labels[sentence],
                'sentence_en': sentence,
                'sentence_zh': translations.get(sentence, sentence),
            }
            for sentence in selected
        ]
    }
    label_path = Path(cfg['paths']['processed_dir']) / 'labels.yaml'
    with label_path.open('w', encoding='utf-8') as f:
        yaml.safe_dump(label_data, f, allow_unicode=True, sort_keys=False)

    print('已保存清单：', manifest_path)
    print('已保存标签：', label_path)


if __name__ == '__main__':
    main()
