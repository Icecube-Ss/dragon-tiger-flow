# dragon-tiger-flow · 龙虎榜席位资金流向

抓取 A 股龙虎榜买卖前五席位，按**榜单类型分层、层内去重、层间不合并**的规则聚合买入/卖出/净额，生成遵循 Apple HIG（UI_Design.md）的自包含 HTML 资金看板。

## 核心特性

- **分层去重**：单日榜 / 三日累计榜 / 严重异常累计榜各自独立统计，层间不合并（累计榜是单日榜的包含口径，跨层相加必然重复）。这是本技能区别于简单"排除累计榜"方案的关键。
- **滚动窗口**：以执行当天为基准自动滚动到最近 N 个交易日（默认 5），无榜标的显式跳过。
- **Apple HIG 看板**：设计 token、浅/深双主题（跟随系统 + 页面内切换）、1440×900 桌面口径，内联 ECharts 零外部依赖。
- **A 股配色**：红涨绿跌（红色=买入/净流入，绿色=卖出/净流出）。
- **跨 Agent**：WorkBuddy / Qoder / Codex / Claude Code 均可用，聚合与看板脚本仅依赖 Python 标准库。

## 目录结构

```
dragon-tiger-flow/
├── skills/dragon-tiger-flow/
│   ├── SKILL.md                 # 技能定义（含 YAML frontmatter）
│   ├── skill.json               # 发布元数据
│   ├── scripts/
│   │   ├── aggregate.py         # 分层去重聚合引擎
│   │   ├── build_dashboard.py   # 看板生成器
│   │   └── echarts.min.js       # 内联图表库
│   ├── references/
│   │   ├── data-rules.md        # 数据口径与 JSON 契约
│   │   ├── interaction.md       # 前置卡片交互
│   │   └── ui-design.md         # 版面设计规则
│   ├── assets/
│   │   └── (看板产物存放目录)
│   └── config/
│       ├── targets.example.json
│       └── lhb_input.example.json
└── README.md
```

## 快速使用

```bash
# 1. 整理输入 JSON（参考 config/lhb_input.example.json）
# 2. 分层聚合
python scripts/aggregate.py --input lhb_input.json --output lhb_agg.json

# 3. 生成看板
python scripts/build_dashboard.py \
  --input lhb_agg.json \
  --echarts scripts/echarts.min.js \
  --out 龙虎榜席位资金看板.html \
  --window "2026-11-25 至 12-01"

# 4. 校验
node --check _check_biz.js
```

## 发布

截图为技能发布表单，字段来源：

| 表单字段 | 来源 / 推荐填写 |
|---|---|
| Skill 文件 | 本目录的 `dragon-tiger-flow.zip`（根目录含 SKILL.md） |
| Slug | `dragon-tiger-flow` |
| 显示名称 | 龙虎榜席位资金流向 |
| 描述（≤50字） | **手动填写**：`龙虎榜席位按单日/累计分层去重聚合，生成 Apple HIG 风格自包含 HTML 资金看板。`（43字） |
| 示例问句 | 添加：`查询近五日龙虎榜席位资金` / `生成龙虎榜资金看板` |
| 分类 | 下拉选择「金融」或「数据分析」类目 |
| 标签 | `龙虎榜,席位,资金流向`（≤3个，逗号分割） |
| 版本号 | `1.0.0` |
| 版本日期 | `2026-12-01` |
| 简介 | 留空自动取 SKILL.md 的 description，或手动精简 |

> 注意：SKILL.md 的 `description` 为 220 字，超出表单"描述"字段的 50 字上限；该字段请手动填写上表推荐的 43 字版本，"简介"字段可留空自动取 SKILL.md 全文。

## 免责声明

本技能输出基于公开数据与量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。
