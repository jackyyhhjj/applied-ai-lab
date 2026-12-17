# Qwen2.5 中文情感分类

LoRA 监督微调、偏好训练与适配器重载。

在 ChnSentiCorp 固定分层 100 条样本上，基座、SFT、DPO 分别为 83、88、88 条正确。详见 [原始指标](metrics.json)。DPO 使用 32 组训练偏好对，本轮测试未观察到额外准确率收益。

原环境使用 CUDA 12.4 版 PyTorch。准备好网络与模型缓存空间后依次运行，亦可用 QWEN_MODEL 指向本地 Qwen2.5-0.5B 目录。

```sh
python -m pip install -r requirements.txt
python 01_prepare_data.py
python 02_lora_training.py
python 03_check_adapter.py
```
