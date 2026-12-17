# 于鸿嘉 / AI 应用与软件工程

[在线简历](https://jackyyhhjj.github.io/hongjia/) · [技术博客](https://jackyyhhjj.github.io/)

从视频关键点识别、模型微调到可追溯的业务办理。每个目录独立运行，Python 项目建议各自建虚拟环境。包含课程实验与 AI 辅助开发作品。

| 项目 | 技术重点 |
| --- | --- |
| [校园事务智能体](campus-agent/) | 返回证据、低置信度拒答、人工确认与 SQLite 幂等写入。 |
| [掌间 · 双手追踪与实时交互](palm/) | 42 个关键点、核岭辅助分类与 GPU 局部重检。 |
| [动语 · 连续手语句子识别](sign-sentence/) | 多尺度时序卷积与注意力池化，在固定的 101 类句子中预测。 |
| [Qwen2.5 中文情感分类](qwen-post-training/) | LoRA 监督微调、偏好训练与适配器重载。 |
| [松间礼物 · 三维照片工坊](pine/) | 圈选照片并映射到三维场景，支持 PNG、GIF 和 GLB 输出。 |
| [轻录屏 · Windows 音视频采集](recorder/) | 分别控制系统声与麦克风，合成 H.264 MP4。 |
| [移动端投票](vote/) | React、Express 和 SQLite 实现投票创建、限次和结果统计。 |
| [互动抽奖](wheel/) | 独立 HTML 页面，使用虚构名单演示等概率抽取。 |

## 独立仓库

[单层注意力与 KV 缓存评测](https://github.com/jackyyhhjj/qwen-kv-lab) · [慢病随访工作台](https://github.com/jackyyhhjj/followup-workbench) · [Agnes 本地智能体](https://github.com/jackyyhhjj/agnes-local-agent)

## 下一步

- 按参与者划分手势测试集，测量双手交叉时的漏检率与端侧延迟。
- 把拒答、误调用和重复提交用例加入自动化回归测试。


## 嵌入式实践

[STM32 农业大棚环境监测](greenhouse/) · 项目说明，暂未收录工程源码。
