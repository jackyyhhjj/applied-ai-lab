import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from config import load_config
from prepare_landmarks import extract_video


DEFAULT_ROOT = Path("external_test_videos") / "Indian Sign Language Greetings Dataset - Sub Variant of INCLUDE"

MAPPINGS = {
    "Thank you": "thank you so much",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--holdout-per-class", type=int, default=3)
    parser.add_argument("--limit-per-class", type=int, default=None)
    args = parser.parse_args()

    cfg = load_config()
    root = Path(args.root)
    if not root.exists():
        print("未找到外部视频目录：{}".format(root))
        return

    selected = list(cfg["data"]["selected_sentences"])
    labels = {sentence: idx for idx, sentence in enumerate(selected)}
    translations = cfg["data"]["chinese_translations"]
    sequence_length = int(cfg["data"]["sequence_length"])

    out_dir = Path(cfg["paths"]["processed_dir"]) / "external_landmarks"
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    candidates = []
    for external_name, target_sentence in MAPPINGS.items():
        if target_sentence not in labels:
            print("跳过映射 {} -> {}：目标类别不在当前模型中".format(external_name, target_sentence))
            continue
        class_dir = root / external_name
        videos = sorted([p for p in class_dir.glob("*") if p.suffix.lower() in {".mp4", ".avi", ".mov", ".mkv", ".wmv"}])
        usable = videos[args.holdout_per_class :]
        if args.limit_per_class is not None:
            usable = usable[: args.limit_per_class]
        for video in usable:
            candidates.append((external_name, target_sentence, video))

    total = len(candidates)
    print("开始外部微调数据预处理：共 {} 个视频。".format(total))
    for i, (external_name, target_sentence, video_path) in enumerate(candidates):
        label = labels[target_sentence]
        safe_name = "external_{}_{:04d}.npy".format(label, i)
        out_path = out_dir / safe_name
        print("[{}/{}] 正在提取 {} -> {} | {}".format(i + 1, total, external_name, target_sentence, video_path), flush=True)
        if not out_path.exists():
            try:
                seq = extract_video(video_path, sequence_length)
                np.save(out_path, seq.astype(np.float32))
            except Exception as exc:
                print("跳过 {}：{}".format(video_path, exc))
                continue
        rows.append(
            {
                "path": str(out_path).replace("\\", "/"),
                "label": label,
                "sentence_en": target_sentence,
                "sentence_zh": translations.get(target_sentence, target_sentence),
                "video_path": str(video_path).replace("\\", "/"),
                "source": "external_greetings",
                "external_label": external_name,
            }
        )
        print("[{}/{}] 已保存 {}".format(i + 1, total, out_path), flush=True)

    manifest = pd.DataFrame(rows)
    manifest_path = Path(cfg["paths"]["processed_dir"]) / "external_manifest.csv"
    manifest.to_csv(manifest_path, index=False, encoding="utf-8-sig")
    print("已保存外部微调清单：{}".format(manifest_path))


if __name__ == "__main__":
    main()
