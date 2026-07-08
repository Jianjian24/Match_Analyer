# 数据与缓存说明

本文档描述 API-Football 端点、本地缓存结构及字段映射。

## API 端点

Base URL: `https://v3.football.api-sports.io`

请求头: `x-apisports-key: {API_FOOTBALL_KEY}`

### 赛季比赛列表

```
GET /fixtures?league=39&season=2024&status=FT-AET-PEN
```

返回该赛季所有已结束比赛的基本信息（含 fixture ID）。

### 批量比赛详情（含 events）

免费版 **不支持** `ids` 批量参数，需逐场请求：

```
GET /fixtures?id={fixture_id}
```

返回单场比赛完整数据（含 `events`）。也可单独拉事件：

```
GET /fixtures/events?fixture={fixture_id}
```

## 免费版配额策略

| 操作 | 调用次数 |
|------|---------|
| 赛季比赛列表 | 1 |
| 单场比赛详情 | 1/场 |
| 英超单赛季全量 | ~381（需分多天拉取） |

本项目默认每次运行最多 **90 次** API 调用（`config.API_DEFAULT_MAX_CALLS_PER_RUN`），已缓存的场次跳过。多次运行 CLI 可逐步补全：

```bash
python scripts/fetch_data.py --league 39 --seasons 2024
# 次日继续，已缓存的 0 次调用
```
- `fixture` — 比赛元信息、状态
- `teams` — 主客队
- `goals` — 终场比分
- `events` — 进球、红黄牌、换人等时间轴事件

> 付费版可使用 `ids` 批量参数（每批最多 20 场），免费版请使用 `id` 单场请求。

## 缓存目录结构

```
data/cache/
├── fixtures/
│   ├── league_39_season_2024.json       # 赛季列表（完整 API 响应）
│   ├── league_39_season_2025.json
│   └── detail/
│       ├── 1208021.json                 # 单场比赛详情
│       └── ...
└── meta/
    ├── cache_index.json                 # 缓存索引（key → fetched_at, ttl）
    ├── api_usage.json                   # 每日 API 调用计数
    └── {cache_key}.meta.json            # 单条缓存元数据
```

## TTL 策略

| 数据类型 | TTL | 说明 |
|----------|-----|------|
| 已结束比赛详情 (`FT/AET/PEN`) | 永久 | 结果不会再变 |
| 进行中比赛 | 60 秒 | 实时更新 |
| 当前赛季列表 | 6 小时 | 可能有新比赛结束 |
| 历史赛季列表 | 永久 | 赛季已结束 |

使用 `--force` 或 Streamlit 侧边栏「强制刷新」可绕过缓存。

## events 字段映射

进球事件示例：

```json
{
  "time": { "elapsed": 73, "extra": null },
  "team": { "id": 33, "name": "Manchester United" },
  "player": { "name": "Marcus Rashford" },
  "type": "Goal",
  "detail": "Normal Goal"
}
```

| 字段 | 用途 |
|------|------|
| `type` | 事件类型，`Goal` 为进球 |
| `time.elapsed` | 比赛分钟（用于 80 分钟判定） |
| `time.extra` | 补时分钟（展示用，80 分钟判定仅用 elapsed） |
| `team.id` | 与主/客队 ID 对比确定进球方 |
| `detail` | `Normal Goal` / `Penalty` / `Own Goal` 等 |

## 80 分钟比分还原逻辑

`src/score.py` 中 `score_at_minute(events, minute=80)`：

1. 筛选 `type == "Goal"` 的事件
2. 仅累计 `time.elapsed <= 80` 的进球
3. 按 `team.id` 区分主客队比分

终场比分取自 `goals.home` / `goals.away`，与 80 分钟比分对比判断是否变化。

## API 配额估算

英超单赛季约 380 场比赛：

- 列表：1 次
- 详情：1 次/场（免费版逐场请求）
- **单赛季全量：约 381 次**（需分多天完成）
- **已缓存场次：0 次**

免费档 100 次/天，建议每天运行一次 CLI 逐步补全缓存。

## 常用联赛 ID

| 联赛 | ID |
|------|-----|
| 英超 | 39 |
| 西甲 | 140 |
| 德甲 | 78 |
| 意甲 | 135 |
| 法甲 | 61 |

可在 `config.py` 中修改 `DEFAULT_LEAGUE_ID` 与 `DEFAULT_SEASONS`。

## 分析逻辑

`src/analyzer.py` 对每场有 events 缓存的比赛：

1. 用 `score_at_minute(events, 80)` 还原 80 分钟比分
2. 与终场比分对比，标记 `changed`
3. 按比分、局势分组汇总不变概率

```bash
python scripts/analyze.py --seasons 2024
python scripts/analyze.py --seasons 2024 --minute 75   # 自定义时间点
```
