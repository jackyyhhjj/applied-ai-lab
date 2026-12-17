# 掌间 · 双手追踪与实时交互

42 个关键点、核岭辅助分类与 GPU 局部重检。

Windows、Python 3.10。用 python -m pip install -r requirements.txt 安装依赖。下载 [MediaPipe 手势模型](https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task) 为 gesture.task，将 [OpenCV Zoo 手部模型](https://huggingface.co/opencv/handpose_estimation_mediapipe) 的原始 ONNX 文件保存为 hand.onnx。模型均放在本目录。

下载 [公开手势样本](https://storage.googleapis.com/mediapipe-tasks/gesture_recognizer/rps_data_sample.zip)，依次运行

```powershell
python train_pose.py rps_data_sample.zip
Copy-Item pose_candidate.npz pose.npz
python palm.py
```

python receive.py 可接收本机 UDP 骨架包。python trinity.py 启动指尖交互。两个 .fx 文件是程序生成的特效帧档案。

原实验 482 张有效图片，361 张训练、121 张留出。三种目标手势单帧命中分别为 25/27、29/31、29/32，合计 83/90，原方案为 73/90。其余 31 张属 none 类。历史几何规则调试用过整批图片，留出集只对辅助分类器训练隔离，未按人物划分，不能代表真实遮挡表现。
