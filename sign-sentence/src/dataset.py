import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset


class SignSentenceDataset(Dataset):
    def __init__(self, manifest_path, augment=False, augment_cfg=None):
        self.df = pd.read_csv(manifest_path)
        if self.df.empty:
            raise ValueError("Manifest is empty: {}".format(manifest_path))
        self.augment = augment
        self.augment_cfg = augment_cfg or {}

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        x = np.load(row["path"]).astype(np.float32)
        if self.augment:
            x = augment_sequence(x, self.augment_cfg)
        y = int(row["label"])
        return torch.from_numpy(x), torch.tensor(y, dtype=torch.long)


def augment_sequence(x, cfg):
    x = x.copy()
    rng = np.random.default_rng()
    noise_std = float(cfg.get("noise_std", 0.015))
    scale_range = float(cfg.get("scale_range", 0.08))
    shift_range = float(cfg.get("shift_range", 0.06))
    dropout_prob = float(cfg.get("dropout_prob", 0.04))
    time_mask_prob = float(cfg.get("time_mask_prob", 0.08))

    if scale_range > 0:
        scale = rng.uniform(1.0 - scale_range, 1.0 + scale_range)
        x[:, :] *= scale

    if shift_range > 0:
        shift_x = rng.uniform(-shift_range, shift_range)
        shift_y = rng.uniform(-shift_range, shift_range)
        for start, step in ((0, 3), (21 * 3, 3), (21 * 3 * 2, 4)):
            end = min(x.shape[1], start + (21 * step if step == 3 else 7 * step))
            x[:, start:end:step] += shift_x
            x[:, start + 1:end:step] += shift_y

    if noise_std > 0:
        visible = np.abs(x) > 1e-6
        x[visible] += rng.normal(0.0, noise_std, size=int(visible.sum())).astype(np.float32)

    if dropout_prob > 0:
        # Drop individual hand keypoints, simulating MediaPipe misses and mild occlusion.
        for hand_start in (0, 21 * 3):
            mask = rng.random((x.shape[0], 21)) < dropout_prob
            for j in range(21):
                x[mask[:, j], hand_start + j * 3 : hand_start + j * 3 + 3] = 0.0

    if time_mask_prob > 0 and rng.random() < time_mask_prob:
        length = x.shape[0]
        mask_len = max(1, int(length * rng.uniform(0.04, 0.12)))
        start = int(rng.integers(0, max(1, length - mask_len + 1)))
        if start > 0:
            x[start : start + mask_len] = x[start - 1]

    return x.astype(np.float32)
