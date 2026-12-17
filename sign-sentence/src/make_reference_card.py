from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont

from config import load_config


FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]


DEFAULT_SENTENCES = [
    "can i help you",
    "i need water",
    "thank you so much",
    "you are welcome",
    "nice to meet you",
    "help me",
]


def load_font(size):
    for font_path in FONT_CANDIDATES:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def find_video(corpus_root, sentence):
    root = corpus_root / "Videos_Sentence_Level" / sentence
    videos = sorted(root.glob("*.MP4")) + sorted(root.glob("*.mp4"))
    return videos[0] if videos else None


def sample_frames(video_path, count=6):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return []
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total <= 0:
        cap.release()
        return []

    targets = {max(0, min(total - 1, int(total * i / (count + 1)))) for i in range(1, count + 1)}
    frames = []
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx in targets:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frames.append(Image.fromarray(frame))
        idx += 1
    cap.release()
    return frames[:count]


def make_sentence_sheet(sentence, zh, video_path, out_dir):
    title_font = load_font(30)
    small_font = load_font(22)
    frames = sample_frames(video_path)
    if not frames:
        return None

    thumb_w, thumb_h = 210, 150
    canvas = Image.new("RGB", (thumb_w * 3 + 80, thumb_h * 2 + 135), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((30, 22), sentence, fill=(20, 35, 50), font=title_font)
    draw.text((30, 62), zh, fill=(35, 95, 180), font=small_font)
    for i, frame in enumerate(frames):
        frame = frame.resize((thumb_w, thumb_h))
        x = 30 + (i % 3) * (thumb_w + 10)
        y = 105 + (i // 3) * (thumb_h + 12)
        canvas.paste(frame, (x, y))
        draw.rectangle((x, y, x + thumb_w - 1, y + thumb_h - 1), outline=(210, 218, 230), width=2)
        draw.text((x + 8, y + 8), str(i + 1), fill=(220, 35, 35), font=small_font)

    name = sentence.lower().replace(" ", "_").replace("/", "_") + "_sheet.png"
    out_path = out_dir / name
    canvas.save(out_path)
    return out_path


def make_overview(sheets, out_dir):
    if not sheets:
        return None
    title_font = load_font(34)
    small_font = load_font(22)
    thumbs = []
    for sheet in sheets[:4]:
        img = Image.open(sheet).convert("RGB")
        img.thumbnail((520, 310), Image.LANCZOS)
        thumbs.append((sheet, img.copy()))

    canvas = Image.new("RGB", (1120, 760), (244, 247, 250))
    draw = ImageDraw.Draw(canvas)
    draw.text((34, 24), "连续手语句子动作参考图", fill=(20, 35, 50), font=title_font)
    draw.text((34, 70), "每张小图从数据集视频中抽取关键帧，可照着验证模型识别。", fill=(80, 90, 105), font=small_font)
    for i, (_, img) in enumerate(thumbs):
        x = 34 + (i % 2) * 535
        y = 115 + (i // 2) * 315
        canvas.paste(img, (x, y))
        draw.rectangle((x, y, x + img.width - 1, y + img.height - 1), outline=(205, 214, 226), width=2)

    out_path = out_dir / "sample_reference_grid.png"
    canvas.save(out_path)
    return out_path


def main():
    cfg = load_config()
    corpus_root = Path(cfg["paths"]["corpus_root"]).resolve()
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    selected = []
    for sentence in DEFAULT_SENTENCES:
        if sentence in cfg["data"]["selected_sentences"]:
            selected.append(sentence)
    for sentence in cfg["data"]["selected_sentences"]:
        if len(selected) >= 6:
            break
        if sentence not in selected:
            selected.append(sentence)

    sheets = []
    for sentence in selected:
        zh = cfg["data"]["chinese_translations"].get(sentence, sentence)
        video = find_video(corpus_root, sentence)
        if video is None:
            print("未找到视频：{}".format(sentence), flush=True)
            continue
        out = make_sentence_sheet(sentence, zh, video, out_dir)
        if out:
            sheets.append(out)
            print("已生成样例图：{}".format(out), flush=True)

    overview = make_overview(sheets, out_dir)
    if overview:
        print("已生成总览图：{}".format(overview), flush=True)


if __name__ == "__main__":
    main()
