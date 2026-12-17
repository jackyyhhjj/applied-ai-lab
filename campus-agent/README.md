# 校园事务智能体

返回证据、低置信度拒答、人工确认与 SQLite 幂等写入。

知识库是教学示例。自建固定用例中，原始 TF-IDF 命中 20/24，加入别名、阈值和拒答规则后为 23/24。结果仅对应这组样本。

```sh
python check_core.py
python evaluate.py --frozen
python -m pip install -r requirements.txt
python scripts/independent_checks.py
python -m streamlit run app.py
```

默认使用本地模式。可选模型接口从本地 .env 读取 API_KEY、API_BASE_URL、API_MODEL。请只输入演示数据。
