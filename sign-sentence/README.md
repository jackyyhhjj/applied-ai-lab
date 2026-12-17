# 动语 · 连续手语句子识别

多尺度时序卷积与注意力池化，在固定的 101 类句子中预测。

原实验使用 ISL-CSLTR 的 492 段视频。需自行取得数据使用权，在 config.yaml 设置 corpus_root。翻译映射可按需提供。请在 Python 3.10 环境运行。

```sh
python -m pip install -r requirements.txt Pillow
python src/prepare_landmarks.py
python src/train.py
python src/evaluate.py
python src/demo.py
```

仓库不含视频、训练权重或个人录像。模型输出固定句子类别。
