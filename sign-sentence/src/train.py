import argparse
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import pandas as pd
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Subset

from config import load_config
from dataset import SignSentenceDataset
from model import SignSentenceNet, count_parameters
from seed import set_seed


def make_train_val_split(df, val_ratio, seed):
    rng = np.random.default_rng(seed)
    train_idx = []
    val_idx = []
    for _, group in df.groupby("label"):
        indices = group.index.to_numpy()
        rng.shuffle(indices)
        if len(indices) <= 2:
            train_idx.extend(indices.tolist())
            continue
        n_val = max(1, int(round(len(indices) * val_ratio)))
        n_val = min(n_val, len(indices) - 1)
        val_idx.extend(indices[:n_val].tolist())
        train_idx.extend(indices[n_val:].tolist())
    rng.shuffle(train_idx)
    rng.shuffle(val_idx)
    return np.asarray(train_idx), np.asarray(val_idx)


def run_epoch(model, loader, criterion, device, optimizer=None, clip_norm=1.0):
    train = optimizer is not None
    model.train(train)
    total_loss = 0.0
    total = 0
    correct = 0
    with torch.set_grad_enabled(train):
        for x, y in loader:
            x = x.to(device)
            y = y.to(device)
            logits = model(x)
            loss = criterion(logits, y)
            if train:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), clip_norm)
                optimizer.step()
            total_loss += float(loss.item()) * x.size(0)
            pred = logits.argmax(dim=1)
            correct += int((pred == y).sum().item())
            total += int(x.size(0))
    return total_loss / max(1, total), correct / max(1, total)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--epochs", type=int, default=None)
    args = parser.parse_args()

    cfg = load_config(args.config)
    set_seed(int(cfg["project"]["seed"]))
    processed = Path(cfg["paths"]["processed_dir"])
    manifest = processed / "manifest.csv"
    train_manifest = processed / "train_manifest_runtime.csv"
    base_df = pd.read_csv(manifest)
    external_manifest = processed / "external_manifest.csv"
    if bool(cfg["training"].get("use_external_finetune", False)) and external_manifest.exists():
        external_df = pd.read_csv(external_manifest)
        runtime_df = pd.concat([base_df, external_df], ignore_index=True)
        runtime_df.to_csv(train_manifest, index=False, encoding="utf-8-sig")
        print("已加入外部微调样本：{} 条".format(len(external_df)))
    else:
        train_manifest = manifest

    dataset = SignSentenceDataset(train_manifest)
    indices = np.arange(len(dataset))
    labels = dataset.df["label"].values
    base_indices = np.arange(len(base_df))
    base_labels = base_df["label"].values
    train_idx, val_idx = make_train_val_split(
        base_df,
        float(cfg["training"]["validation_ratio"]),
        int(cfg["project"]["seed"]),
    )
    if len(dataset) > len(base_df):
        external_idx = np.arange(len(base_df), len(dataset))
        train_idx = np.concatenate([train_idx, external_idx])

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = SignSentenceNet(
        input_dim=dataset[0][0].shape[1],
        num_classes=len(cfg["data"]["selected_sentences"]),
        hidden_channels=int(cfg["model"]["hidden_channels"]),
        dropout=float(cfg["model"]["dropout"]),
    ).to(device)
    train_counts = np.bincount(labels[train_idx], minlength=len(cfg["data"]["selected_sentences"]))
    class_weights = 1.0 / np.sqrt(np.maximum(train_counts, 1))
    class_weights = class_weights / class_weights.mean()
    criterion = nn.CrossEntropyLoss(weight=torch.tensor(class_weights, dtype=torch.float32, device=device))
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=float(cfg["training"]["learning_rate"]),
        weight_decay=float(cfg["training"]["weight_decay"]),
    )
    epochs = args.epochs or int(cfg["training"]["epochs"])
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)
    train_loader = DataLoader(
        Subset(
            SignSentenceDataset(
                train_manifest,
                augment=bool(cfg["training"].get("augment", {}).get("enabled", True)),
                augment_cfg=cfg["training"].get("augment", {}),
            ),
            train_idx,
        ),
        batch_size=int(cfg["training"]["batch_size"]),
        shuffle=True,
        num_workers=0,
    )
    val_loader = DataLoader(
        Subset(dataset, val_idx),
        batch_size=int(cfg["training"]["batch_size"]),
        shuffle=False,
        num_workers=0,
    )

    run_dir = Path(cfg["paths"]["run_dir"])
    run_dir.mkdir(parents=True, exist_ok=True)
    best_path = run_dir / "best_model.pth"

    print("设备={} 样本数={} 参数量={}".format(device, len(dataset), count_parameters(model)))
    best_acc = -1.0
    bad = 0
    start = time.time()
    for epoch in range(1, epochs + 1):
        train_loss, train_acc = run_epoch(
            model,
            train_loader,
            criterion,
            device,
            optimizer,
            float(cfg["training"]["gradient_clip_norm"]),
        )
        val_loss, val_acc = run_epoch(model, val_loader, criterion, device)
        scheduler.step()
        print(
            "轮次={:03d} 训练损失={:.4f} 训练准确率={:.3f} 验证损失={:.4f} 验证准确率={:.3f}".format(
                epoch, train_loss, train_acc, val_loss, val_acc
            )
        )
        if val_acc > best_acc:
            best_acc = val_acc
            bad = 0
            torch.save(
                {
                    "model_state": model.state_dict(),
                    "config": cfg,
                    "input_dim": dataset[0][0].shape[1],
                    "num_classes": len(cfg["data"]["selected_sentences"]),
                },
                best_path,
            )
        else:
            bad += 1
            if bad >= int(cfg["training"]["patience"]):
                print("提前停止。")
                break
    print("最佳验证准确率={:.3f} 耗时={:.1f}秒".format(best_acc, time.time() - start))
    print("模型已保存到={}".format(best_path))


if __name__ == "__main__":
    main()
