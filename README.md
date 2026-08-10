# AI Stock - A股短线右侧量化交易策略

> 只玩热门股票的短线右侧量化交易投机者

## 项目简介

本项目是一个基于 WorkBuddy Skill 的 A 股短线右侧量化交易策略框架。通过 MCP 选股工具获取热门龙头股，结合技术面量化指标（MACD/RSI/KDJ/均线/量价等）进行右侧交易决策。

### 三大核心关键词

- **热门股票**：通过 MCP 选股工具筛选涨幅高、交易量大、热门板块、机构评分高的龙头股
- **右侧交易**：确认趋势后再入场（涨了再买），不抄底、不猜底，利用上涨惯性获利
- **量化交易**：以技术面分析为核心驱动力，通过量化指标信号矩阵进行买入/卖出/持有决策

## 目录结构

```
ai-stock/
├── README.md                              # 本文件
├── .gitignore
├── A股短线右侧量化交易策略文档.md            # 完整策略文档（10章节）
├── a-share-short-term-right-side-trading/  # WorkBuddy Skill
│   ├── SKILL.md                           # 主流程：选股→入场→每小时分析→卖出/止损
│   ├── references/
│   │   ├── strategy_document.md           # 完整策略文档
│   │   ├── signal_matrix.md              # 信号矩阵 + 指标计算公式
│   │   └── risk_management.md            # 四层止损 + 分级减仓 + 风控红线
│   └── scripts/
│       └── calculate_indicators.py        # 技术指标计算与信号评估脚本
└── examples/
    └── 明日短线交易股票池_2026-08-11.html   # 选股示例报告
```

## 策略工作流

```
Phase 1: MCP选股 → 多维度交叉筛选热门龙头股
Phase 2: 右侧入场信号确认 → 技术指标信号矩阵验证（买入信号≥3触发）
Phase 3: 每小时分析循环 → 持有/加仓/止损动态决策
Phase 4: 卖出/止损 → 四层止损体系 + 分级减仓策略
```

## 技术指标体系

| 类别 | 指标 | 用途 |
|------|------|------|
| 趋势类 | MA5/MA10/MA20/MA60、EMA、MACD、ADX | 判断趋势方向和强度 |
| 动量类 | RSI(14)、KDJ、MTM、ROC | 衡量超买超卖和动量 |
| 量价类 | 成交量比率、OBV、换手率 | 验证趋势真实性 |
| 形态类 | 金叉死叉、顶背离、阳包阴、放量突破 | 捕捉拐点信号 |

## 信号矩阵

### 买入信号（≥3个触发买入）

1. MA5 > MA10 > MA20（均线多头排列）
2. MACD 金叉或红柱放大
3. RSI(14) 在 50-80 强势区
4. KDJ 金叉且 J < 80
5. 成交量 > 5日均量 1.5倍
6. 收盘价站上 MA20
7. 当日阳线实体 > 2%

### 卖出信号（≥2个触发卖出）

1. MA5 下穿 MA10（均线死叉）
2. MACD 死叉或绿柱放大
3. RSI(14) > 80 超买
4. KDJ 死叉且 J > 90
5. 顶背离信号
6. 放量长上影线
7. 跌破 MA20

## 风险管理

### 四层止损体系

| 止损类型 | 触发条件 | 动作 |
|----------|----------|------|
| 硬止损 | 亏损 ≥ 5% | 立即清仓 |
| 技术止损 | 跌破 MA20 + MACD 死叉 | 卖出 50% |
| 时间止损 | 持有 3 天无盈利 | 减仓 30% |
| 板块止损 | 板块整体走弱 | 清仓 |

### 分级减仓策略

| 浮亏幅度 | 减仓比例 |
|----------|----------|
| 0-2% | 减 10%（试探性减仓） |
| 2-5% | 减 20% |
| 5-8% | 减 30% |
| >8% | 清仓 |

## 技术指标脚本使用

```bash
# 从 CSV 文件分析
python calculate_indicators.py -i stock_data.csv

# 从 JSON 数据分析 + 持仓盈亏评估
python calculate_indicators.py -j '{"date":[...],"close":[...]}' -b 25.30

# JSON 格式输出（方便程序化处理）
python calculate_indicators.py -i stock_data.csv -o json
```

## 安装方式

### 方式一：直接安装到 WorkBuddy

将 `a-share-short-term-right-side-trading` 目录复制到：

- **用户级**：`~/.workbuddy/skills/`（跨所有项目可用）
- **项目级**：`{workspace}/.workbuddy/skills/`（仅当前项目可用）

### 方式二：打包安装

```bash
# 打包
cd a-share-short-term-right-side-trading
zip -r ../a-share-short-term-right-side-trading.zip .

# 在 WorkBuddy 中通过 Skill 管理界面导入 zip 包
```

## 参考的开源项目

| 项目 | 参考价值 |
|------|----------|
| [quantitativeproject1](https://github.com/Charon2024/quantitativeproject1) | 涨停股筛选 + 多维评分体系 |
| [quantitative-trading-strategy](https://github.com/starbeef666/quantitative-trading-strategy) | 分级减仓策略 |
| [cn-stock-agent](https://github.com/WolkenZhen/cn-stock-agent) | 5大因子加权评分 |
| [AlphaStock_A](https://github.com/LYF8533/AlphaStock_A) | 动量因子选股逻辑 |
| [aiagents-stock](https://github.com/zaleqzzhang/aiagents-stock) | 多Agent协作 + 龙虎榜跟踪 |

## 免责声明

本项目仅供学习和研究使用，不构成任何投资建议。股市有风险，投资需谨慎。使用者需自行承担所有交易风险。

## License

MIT
