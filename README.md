# Data Analysis Skill

一个面向 Codex 的数据分析 skill。它帮助 Codex 在给出结论前检查数据质量、选择与问题匹配的方法、验证结果，并把观察、推断和建议明确区分。

## 能力

- 分析 CSV、TSV、JSON、JSONL、Excel、Parquet 等结构化数据。
- 快速画像字段类型、缺失值、重复行、唯一值及数值分布。
- 支持描述性分析、分组比较、关系分析、时间趋势、预测和因果问题判断。
- 默认不输出原始样例值，降低敏感信息进入分析报告的风险。
- 输出可复现的分析代码、图表、数据质量问题和决策建议。

## 安装

将仓库克隆到 Codex 的 skills 目录：

```powershell
Set-Location "$env:USERPROFILE\.codex\skills"
git clone https://github.com/cjh129/data-analysis-skill.git data-analysis
```

也可以在 Codex 中通过 `$data-analysis` 显式调用。

## 使用

把数据文件交给 Codex，并说明想回答的问题，例如：

```text
使用 $data-analysis 分析这份销售数据，找出最近三个月收入变化的主要原因，并说明数据质量对结论的影响。
```

也可以单独运行数据画像工具：

```bash
python scripts/profile_data.py data/sales.csv
python scripts/profile_data.py data/workbook.xlsx --sheet Sales
python scripts/profile_data.py data/events.parquet --json
```

只有在确认数据不含敏感信息时，才使用 `--samples 3` 查看少量原始值。

## 开发与测试

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python <skill-creator>/scripts/quick_validate.py .
```

## 设计原则

数据分析的质量不只取决于模型或统计方法，还取决于行粒度、指标定义、缺失机制、时间窗口和数据质量。这个 skill 要求先确定问题与数据含义，再计算结果；因果结论必须有相应的研究设计，相关性本身不足以证明因果。
