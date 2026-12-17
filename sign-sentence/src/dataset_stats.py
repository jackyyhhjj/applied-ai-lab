from pathlib import Path

import pandas as pd

from config import load_config


def main():
    cfg = load_config()
    root = Path(__file__).resolve().parents[1]
    manifest = root / cfg["paths"]["processed_dir"] / "manifest.csv"
    landmarks = root / cfg["paths"]["processed_dir"] / "landmarks"
    if not manifest.exists():
        print("还没有找到 manifest.csv，请先运行全量预处理。")
        return

    df = pd.read_csv(manifest)
    counts = df.groupby("sentence_en").size().sort_values()
    print("当前数据统计")
    print("manifest={}".format(manifest))
    print("样本总数={}".format(len(df)))
    print("句子类别数={}".format(df["sentence_en"].nunique()))
    print("特征文件数={}".format(len(list(landmarks.glob("*.npy"))) if landmarks.exists() else 0))
    print("每类最少样本={}".format(int(counts.min())))
    print("每类最多样本={}".format(int(counts.max())))
    print("每类平均样本={:.2f}".format(float(counts.mean())))
    print("少于3条样本的类别数={}".format(int((counts < 3).sum())))
    print("")
    print("样本最少的类别：")
    for sentence, count in counts.head(10).items():
        print("{}：{}条".format(sentence, count))


if __name__ == "__main__":
    main()
