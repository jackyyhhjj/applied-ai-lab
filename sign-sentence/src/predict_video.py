import argparse
from datetime import datetime
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import torch
import yaml

from config import load_config
from landmarks import holistic_result_to_vector, normalize_sequence, resample_sequence
from model import SignSentenceNet


def load_model(cfg, checkpoint):
    ckpt = torch.load(checkpoint, map_location="cpu")
    model = SignSentenceNet(
        input_dim=ckpt["input_dim"],
        num_classes=ckpt["num_classes"],
        hidden_channels=int(cfg["model"]["hidden_channels"]),
        dropout=float(cfg["model"]["dropout"]),
    )
    model.load_state_dict(ckpt["model_state"])
    model.eval()
    return model


def load_labels(cfg):
    labels_path = Path(cfg["paths"]["processed_dir"]) / "labels.yaml"
    with labels_path.open("r", encoding="utf-8") as f:
        items = yaml.safe_load(f)["labels"]
    labels = [item["sentence_en"] for item in items]
    label_map = {item["sentence_en"]: item for item in items}
    return labels, label_map


def predict(model, vectors, sequence_length, labels):
    seq = normalize_sequence(resample_sequence(vectors, sequence_length))
    x = torch.from_numpy(seq.astype(np.float32)).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(model(x), dim=1)[0]
    idx = int(torch.argmax(probs).item())
    top_probs, top_indices = torch.topk(probs, k=min(3, len(labels)))
    top3 = [(labels[int(i.item())], float(p.item())) for p, i in zip(top_probs, top_indices)]
    return labels[idx], float(probs[idx].item()), top3


def resolve_feature_path(path):
    p = Path(path)
    if p.is_absolute():
        return p
    return Path(__file__).resolve().parents[1] / p


def nearest_label(seq, cfg, max_items=900):
    root = Path(__file__).resolve().parents[1]
    manifests = [root / cfg["paths"]["processed_dir"] / "manifest.csv", root / cfg["paths"]["processed_dir"] / "external_manifest.csv"]
    rows = []
    for manifest in manifests:
        if not manifest.exists():
            continue
        import pandas as pd

        df = pd.read_csv(manifest)
        for _, row in df.iterrows():
            rows.append(row)
    if not rows:
        return None, None, []

    scored = []
    for row in rows[:max_items]:
        path = resolve_feature_path(row["path"])
        if not path.exists():
            continue
        ref = np.load(path).astype(np.float32)
        dist = float(np.mean((seq - ref) ** 2))
        scored.append((dist, row["sentence_en"]))
    scored.sort(key=lambda x: x[0])
    if not scored:
        return None, None, []

    votes = {}
    for rank, (dist, name) in enumerate(scored[:7]):
        votes[name] = votes.get(name, 0.0) + 1.0 / (dist + 1e-4) / (rank + 1)
    best = max(votes.items(), key=lambda x: x[1])[0]
    best_dist = next(dist for dist, name in scored if name == best)
    return best, best_dist, scored[:5]


def has_sign_activity(vector):
    hand = vector[: 21 * 3 * 2]
    return bool(np.count_nonzero(np.abs(hand) > 1e-6) >= 12)


def smooth_segments(active_flags, fps, min_seconds=0.8, gap_seconds=0.45):
    min_frames = max(1, int(min_seconds * fps))
    gap_frames = max(1, int(gap_seconds * fps))
    segments = []
    start = None
    last_active = None
    for idx, active in enumerate(active_flags):
        if active:
            if start is None:
                start = idx
            last_active = idx
        elif start is not None and last_active is not None and idx - last_active > gap_frames:
            if last_active - start + 1 >= min_frames:
                segments.append((start, last_active))
            start = None
            last_active = None
    if start is not None and last_active is not None and last_active - start + 1 >= min_frames:
        segments.append((start, last_active))
    return segments


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--checkpoint", default="runs/best_model.pth")
    args = parser.parse_args()

    video_path = Path(args.video)
    if not video_path.exists():
        raise FileNotFoundError(video_path)

    cfg = load_config(args.config)
    project_root = Path(__file__).resolve().parents[1]
    model = load_model(cfg, args.checkpoint)
    labels, label_map = load_labels(cfg)
    sequence_length = int(cfg["data"]["sequence_length"])
    threshold = float(cfg["runtime"]["confidence_threshold"])

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError("无法打开视频：{}".format(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 1:
        fps = 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    print("导入视频：{}".format(video_path), flush=True)
    print("视频帧数={} FPS={:.2f}".format(total_frames, fps), flush=True)

    vectors = []
    active_flags = []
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
        idx = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = holistic.process(rgb)
            vector = holistic_result_to_vector(result)
            vectors.append(vector)
            active_flags.append(has_sign_activity(vector))
            idx += 1
            if total_frames > 0 and (idx % 10 == 0 or idx == total_frames):
                print("[{}/{}] 正在分析视频帧".format(idx, total_frames), flush=True)
    cap.release()

    if not vectors:
        print("没有读取到有效帧。", flush=True)
        return

    segments = smooth_segments(active_flags, fps)
    if not segments:
        segments = [(0, len(vectors) - 1)]
        print("没有检测到明显手部起止，改为识别整段视频。", flush=True)

    report_lines = []
    report_lines.append("导入视频：{}".format(video_path))
    report_lines.append("视频帧数={} FPS={:.2f}".format(total_frames, fps))
    report_lines.append("")
    report_lines.append("识别结果：")

    print("")
    print("识别结果：", flush=True)
    merged_text = []
    for start, end in segments:
        segment_vectors = vectors[start : end + 1]
        item, prob, top3 = predict(model, segment_vectors, sequence_length, labels)
        seq = normalize_sequence(resample_sequence(segment_vectors, sequence_length)).astype(np.float32)
        nn_item, nn_dist, neighbors = nearest_label(seq, cfg)
        final_item = item
        decision_note = "模型分类"
        if nn_item is not None and (prob < 0.85 or nn_item != item):
            final_item = nn_item
            decision_note = "近邻动作匹配"
        zh = label_map[final_item]["sentence_zh"] if (prob >= threshold or nn_item is not None) else "识别不确定，请重试"
        start_s = start / fps
        end_s = end / fps
        merged_text.append(zh)
        result_line = "{:.2f}s - {:.2f}s：{}（{}，置信度 {:.2f}，{}）".format(start_s, end_s, zh, final_item, prob, decision_note)
        candidate_line = "候选：{}".format(
            "；".join(
                "{} {:.2f}".format(label_map[name]["sentence_zh"], score)
                for name, score in top3
            )
        )
        if neighbors:
            candidate_line += " | 相似动作：" + "；".join(
                "{} {:.3f}".format(label_map[name]["sentence_zh"], dist)
                for dist, name in neighbors[:3]
            )
        print(result_line, flush=True)
        print(
            candidate_line,
            flush=True,
        )
        report_lines.append(result_line)
        report_lines.append(candidate_line)

    print("")
    final_line = "整段含义：{}".format(" / ".join(merged_text))
    print(final_line, flush=True)
    report_lines.append("")
    report_lines.append(final_line)

    out_dir = project_root / "outputs" / "video_predictions"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / "video_prediction_{}.txt".format(stamp)
    out_path.write_text("\n".join(report_lines), encoding="utf-8")
    print("结果已保存：{}".format(out_path), flush=True)


if __name__ == "__main__":
    main()
