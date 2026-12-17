import argparse
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import torch
import yaml
from PIL import Image, ImageDraw, ImageFont

from config import load_config
from landmarks import holistic_result_to_vector, normalize_sequence, resample_sequence
from model import SignSentenceNet


FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]


def load_font(size):
    for font_path in FONT_CANDIDATES:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def draw_text(frame, text, xy, color=(255, 255, 255), size=22):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(rgb)
    draw = ImageDraw.Draw(img)
    font = load_font(size)
    draw.text(xy, text, fill=color, font=font)
    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)


def draw_overlay_bar(frame, zh_text, prob=None, en_text=None, extra_text=None):
    h, w = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, h - 145), (w, h), (0, 0, 0), -1)
    frame = cv2.addWeighted(overlay, 0.55, frame, 0.45, 0)
    frame = draw_text(frame, zh_text, (30, h - 104), (255, 255, 255), 28)
    if prob is not None:
        frame = draw_text(frame, f"置信度 {prob:.2f}", (30, h - 66), (200, 200, 200), 18)
    if en_text:
        frame = draw_text(frame, en_text, (w - 360, h - 66), (180, 180, 180), 16)
    if extra_text:
        frame = draw_text(frame, extra_text, (30, h - 28), (180, 220, 255), 14)
    return frame


def predict(model, vectors, sequence_length, labels):
    seq = normalize_sequence(resample_sequence(vectors, sequence_length)).astype(np.float32)
    x = torch.from_numpy(seq.astype(np.float32)).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(model(x), dim=1)[0]
    idx = int(torch.argmax(probs).item())
    top_probs, top_indices = torch.topk(probs, k=min(3, len(labels)))
    top3 = [(labels[int(i.item())], float(p.item())) for p, i in zip(top_probs, top_indices)]
    return labels[idx], float(probs[idx].item()), top3, seq


def resolve_feature_path(path):
    p = Path(path)
    if p.is_absolute():
        return p
    return Path(__file__).resolve().parents[1] / p


def nearest_label(seq, cfg, max_items=900):
    import pandas as pd

    root = Path(__file__).resolve().parents[1]
    manifests = [root / cfg["paths"]["processed_dir"] / "manifest.csv", root / cfg["paths"]["processed_dir"] / "external_manifest.csv"]
    rows = []
    for manifest in manifests:
        if manifest.exists():
            rows.extend(pd.read_csv(manifest).to_dict("records"))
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
        return None, []
    votes = {}
    for rank, (dist, name) in enumerate(scored[:7]):
        votes[name] = votes.get(name, 0.0) + 1.0 / (dist + 1e-4) / (rank + 1)
    return max(votes.items(), key=lambda x: x[1])[0], scored[:3]


def has_hand_landmarks(result):
    return result.left_hand_landmarks is not None or result.right_hand_landmarks is not None


def summarize_recording_quality(hand_seen_flags):
    if not hand_seen_flags:
        return 0.0
    return sum(1 for flag in hand_seen_flags if flag) / len(hand_seen_flags)


def format_top3(top3, label_map):
    if not top3:
        return ""
    return "候选：" + "；".join(
        "{} {:.2f}".format(label_map[name]["sentence_zh"], score)
        for name, score in top3
    )


def finish_prediction(model, vectors, hand_seen_flags, sequence_length, labels, label_map, threshold, cfg):
    hand_ratio = summarize_recording_quality(hand_seen_flags)
    if hand_ratio < 0.35:
        return "手部不清楚，请把双手完整放进画面再试", "", None, "手部入镜率 {:.0%}".format(hand_ratio)
    item, prob, top3, seq = predict(model, vectors, sequence_length, labels)
    nn_item, neighbors = nearest_label(seq, cfg)
    final_item = item
    note = "模型分类"
    if nn_item is not None and (prob < 0.85 or nn_item != item):
        final_item = nn_item
        note = "相似动作匹配"
    result = label_map[final_item]["sentence_zh"] if (prob >= threshold or nn_item is not None) else "识别不确定，请重试"
    similar = ""
    if neighbors:
        similar = " | 相似：" + "；".join("{} {:.2f}".format(label_map[name]["sentence_zh"], dist) for dist, name in neighbors)
    extra = "手部入镜率 {:.0%} | {} | {}{}".format(hand_ratio, note, format_top3(top3, label_map), similar)
    return result, final_item, prob, extra


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--checkpoint", default="runs/best_model.pth")
    args = parser.parse_args()

    cfg = load_config(args.config)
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
        label_items = yaml.safe_load(f)["labels"]
    label_map = {item["sentence_en"]: item for item in label_items}
    labels = [item["sentence_en"] for item in label_items]

    cap = cv2.VideoCapture(int(cfg["runtime"]["camera_index"]))
    if not cap.isOpened():
        raise RuntimeError("Could not open camera.")

    sequence_length = int(cfg["data"]["sequence_length"])
    min_record_seconds = float(cfg["runtime"]["min_record_seconds"])
    max_record_seconds = float(cfg["runtime"]["max_record_seconds"])
    threshold = float(cfg["runtime"]["confidence_threshold"])
    recording = False
    start_time = 0.0
    vectors = []
    hand_seen_flags = []
    result_text = "按空格开始录制一句手语"
    result_en = ""
    result_prob = None
    result_extra = ""
    hint_text = "按空格开始 / 结束录制，q 或 Esc 退出"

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
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            holistic_result = holistic.process(rgb)

            if recording:
                vectors.append(holistic_result_to_vector(holistic_result))
                hand_seen_flags.append(has_hand_landmarks(holistic_result))
                elapsed = time.time() - start_time
                hand_ratio = summarize_recording_quality(hand_seen_flags)
                hint_text = f"录制中 {elapsed:.1f}s | 手部入镜 {hand_ratio:.0%} | 再按空格结束"
                if elapsed >= max_record_seconds:
                    hint_text = "已达到最长时长，自动结束中"
                    recording = False
                    if vectors:
                        result_text, result_en, result_prob, result_extra = finish_prediction(
                            model, vectors, hand_seen_flags, sequence_length, labels, label_map, threshold, cfg
                        )
            else:
                hint_text = "按空格开始录制，按空格结束；q 或 Esc 退出"

            frame = draw_text(frame, hint_text, (24, 18), (230, 230, 230), 18)
            frame = draw_overlay_bar(frame, result_text, result_prob, result_en, result_extra)

            cv2.imshow("Continuous Sign Sentence", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
            if key == 32:
                if not recording:
                    vectors = []
                    hand_seen_flags = []
                    recording = True
                    start_time = time.time()
                    result_text = "录制中..."
                    result_en = ""
                    result_prob = None
                    result_extra = ""
                else:
                    elapsed = time.time() - start_time
                    if elapsed >= min_record_seconds and vectors:
                        result_text, result_en, result_prob, result_extra = finish_prediction(
                            model, vectors, hand_seen_flags, sequence_length, labels, label_map, threshold, cfg
                        )
                        recording = False
                        hint_text = "按空格开始录制，按空格结束；q 或 Esc 退出"
                    else:
                        hint_text = f"录制太短（{elapsed:.1f}s），请继续录制至少 {min_record_seconds:.1f}s"

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
