import argparse
from pathlib import Path

import numpy as np
import torch
import yaml
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from torch.utils.data import DataLoader, Subset

from config import load_config
from dataset import SignSentenceDataset
from model import SignSentenceNet


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--checkpoint", default="runs/best_model.pth")
    parser.add_argument("--split", choices=["val", "all"], default="val")
    args = parser.parse_args()

    cfg = load_config(args.config)
    dataset = SignSentenceDataset(Path(cfg["paths"]["processed_dir"]) / "manifest.csv")
    if args.split == "val":
        indices = np.arange(len(dataset))
        labels_for_split = dataset.df["label"].values
        _, val_idx = train_test_split(
            indices,
            test_size=float(cfg["training"]["validation_ratio"]),
            random_state=int(cfg["project"]["seed"]),
            stratify=labels_for_split if min(np.bincount(labels_for_split)) >= 2 else None,
        )
        eval_dataset = Subset(dataset, val_idx)
        print("评估范围=验证集 样本数={}".format(len(eval_dataset)))
    else:
        eval_dataset = dataset
        print("评估范围=全部样本 样本数={}".format(len(eval_dataset)))
    loader = DataLoader(eval_dataset, batch_size=16, shuffle=False)
    ckpt = torch.load(args.checkpoint, map_location="cpu")
    model = SignSentenceNet(
        input_dim=ckpt["input_dim"],
        num_classes=ckpt["num_classes"],
        hidden_channels=int(cfg["model"]["hidden_channels"]),
        dropout=float(cfg["model"]["dropout"]),
    )
    model.load_state_dict(ckpt["model_state"])
    model.eval()

    labels_path = Path(cfg["paths"]["processed_dir"]) / "labels.yaml"
    with labels_path.open("r", encoding="utf-8") as f:
        labels = yaml.safe_load(f)["labels"]
    target_names = [item["sentence_en"] for item in labels]

    preds, targets = [], []
    with torch.no_grad():
        for x, y in loader:
            logits = model(x)
            preds.extend(logits.argmax(dim=1).numpy().tolist())
            targets.extend(y.numpy().tolist())

    print("准确率={:.4f}".format(accuracy_score(targets, preds)))
    print(
        classification_report(
            targets,
            preds,
            labels=list(range(len(target_names))),
            target_names=target_names,
            zero_division=0,
        )
    )
    print("混淆矩阵：")
    print(confusion_matrix(targets, preds))


if __name__ == "__main__":
    main()
