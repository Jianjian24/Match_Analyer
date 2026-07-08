# Changelog

## v0.2.0 - 2026-07-08

### Added
- `src/analyzer.py`：80 分钟后比分不变概率统计
- `scripts/analyze.py`：命令行分析报告，支持 CSV 导出
- Streamlit「走势统计」标签页：分组柱状图与明细表

### Changed
- API 请求间隔由 0.35s 调整为 **6.5s**（适配免费版约 10 次/分钟限制）
- 429 错误采用指数退避重试（10s → 20s → 40s…）
- Streamlit 拉取时显示进度条
## v0.1.0 - 2026-07-08

### Added
- API-Football 数据拉取（英超 2024/2025 赛季）
- 文件缓存层，减少 API 重复调用
- CLI 脚本 `scripts/fetch_data.py`
- Streamlit Demo：比赛选择、进球时间轴、80 分钟 vs 终场比分对比
- 项目文档 README 与 `docs/DATA.md`

### Changed
- 免费版 API 不支持 `ids` 批量参数，改为逐场 `id` 请求
- 增加 `--limit` 与 `--max-api-calls` 控制单次拉取量
- Streamlit 支持懒加载未缓存比赛的 events
- API 客户端增加请求间隔与 429 重试
