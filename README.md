# Ball - 足球比赛数据分析

基于 [API-Football](https://www.api-football.com/) 的英超比赛数据获取与可视化 Demo，用于分析特定时间点（如 80 分钟）后的比分是否还会变化。

## 功能

- 拉取英超（league=39）近 2 个赛季已结束比赛及进球事件
- 文件缓存，避免重复 API 调用
- Streamlit Demo：选择比赛、查看进球时间轴、对比 80 分钟与终场比分
- API 每日配额追踪（免费档 100 次/天）

## 环境要求

- Python 3.10+
- API-Football 免费账号 API Key

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
cp .env.example .env
```

编辑 `.env`，填入你的 `API_FOOTBALL_KEY`（从 [Dashboard](https://dashboard.api-football.com/) 获取）。

### 3. 拉取数据

```bash
# 拉取英超 2024、2025 赛季（优先使用缓存）
python scripts/fetch_data.py --league 39 --seasons 2024,2025

# 强制刷新某一赛季
python scripts/fetch_data.py --league 39 --seasons 2025 --force
```

首次拉取两赛季约消耗 **40 次** API 调用；之后重复运行走缓存，**0 次**调用。

### 4. 启动 Demo

```bash
# 若 streamlit 命令找不到，用下面这行
python -m python -m streamlit run demo/app.py
```

浏览器打开后，在侧边栏选择赛季、拉取数据，再选择比赛查看可视化。

## 项目结构

```
ball/
├── config.py              # 联赛、赛季、缓存路径等配置
├── scripts/
│   └── fetch_data.py      # CLI 数据拉取
├── src/
│   ├── api_client.py      # API-Football HTTP 客户端
│   ├── cache.py           # 文件缓存
│   ├── fetcher.py         # 比赛列表与详情拉取
│   ├── models.py          # 数据结构
│   └── score.py           # 指定分钟比分还原
├── demo/
│   └── app.py             # Streamlit 可视化
├── data/cache/            # 本地缓存（gitignore）
└── docs/DATA.md           # 缓存与 API 详细说明
```

## API 配额说明

| 操作 | 预估调用次数 |
|------|-------------|
| 单赛季比赛列表 | 1 |
| 单场比赛详情（含 events） | 1 |
| 英超单赛季全量（~380 场） | ~381 |

免费档 **100 次/天**。本项目默认每次运行最多 90 次 API 调用，已缓存场次自动跳过。完整拉取一个赛季需分 **4~5 天** 运行 CLI，或按需懒加载（Streamlit 选择比赛时自动拉取单场）。

**每分钟限速**：免费版约 10 次/分钟，默认每次请求间隔 **6.5 秒**（`config.API_REQUEST_INTERVAL_SEC`）。遇 429 会自动退避重试。

```bash
# 每次运行会尽量多缓存，直到达到配额上限
python scripts/fetch_data.py --league 39 --seasons 2024

# 限制本次只拉 20 场
python scripts/fetch_data.py --league 39 --seasons 2024 --limit 20
```

## 安全提示

- **切勿**将 `.env` 或 API Key 提交到 Git
- 若 Key 已泄露，请在 Dashboard 轮换密钥

## 走势统计

基于缓存数据，统计 80 分钟后比分不变的概率：

```bash
# 命令行输出统计报告
python scripts/analyze.py --seasons 2024

# 导出明细 CSV
python scripts/analyze.py --seasons 2024 --export data/analysis_2024.csv
```

或在 Streamlit 中打开 **「走势统计」** 标签页查看图表。

统计维度包括：
- 整体不变概率
- 按 80 分钟比分分组（如 1:1、0:0）
- 按局势分组（平局 / 主队领先 / 客队领先）
- 80 分钟后进球数分布

> 仅含已缓存 events 的比赛；样本越大结论越可靠，请持续运行 `fetch_data.py` 扩大缓存。

## 下一步

- 统计 80 分钟后比分不变的概率（按比分、联赛分组）
- 实时比赛监控

详见 [CHANGELOG.md](CHANGELOG.md) 与 [docs/DATA.md](docs/DATA.md)。
