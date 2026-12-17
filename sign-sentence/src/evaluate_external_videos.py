import argparse
import subprocess
import sys
from pathlib import Path


DEFAULT_ROOT = Path("external_test_videos") / "Indian Sign Language Greetings Dataset - Sub Variant of INCLUDE"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--limit-per-class", type=int, default=3)
    args = parser.parse_args()

    root = Path(args.root)
    if not root.exists():
        print("未找到外部视频目录：{}".format(root))
        return

    videos = []
    for class_dir in sorted([p for p in root.iterdir() if p.is_dir()]):
        class_videos = sorted(
            [p for p in class_dir.glob("*") if p.suffix.lower() in {".mp4", ".avi", ".mov", ".mkv", ".wmv"}]
        )
        videos.extend((class_dir.name, p) for p in class_videos[: args.limit_per_class])

    if not videos:
        print("没有找到外部验证视频。")
        return

    print("外部验证视频数={}".format(len(videos)))
    for expected, video in videos:
        print("")
        print("真实类别：{} | 视频：{}".format(expected, video))
        subprocess.run([sys.executable, "src/predict_video.py", str(video)], check=False)


if __name__ == "__main__":
    main()
