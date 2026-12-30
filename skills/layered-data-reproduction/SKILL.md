---
name: layered-data-reproduction
description: 为已有测量与分析建立可拆分的 Notebook 复现包。按需要从原始数据、特征表或统计表进入，明确环境依赖，独立导出图件并逐层验收数值和文件。
---

# 分层数据复现

## 确定复现范围

先查用户已给的实验、图件、输入边界、目标目录和运行环境。若缺少会改变交付内容的选择，集中确认起止层级、是否重算上游、运行平台与依赖方式，同时盘点已授权资料。可直接检测的版本与架构先查证。用户说全流程时涵盖全部适用层级。

在复现包中记录 `reproduction_spec.json`，参考[合成请求](assets/reproduction_request.example.json)。在本技能根目录用 Python 3.10 及以上版本核对声明。

```sh
python scripts/validate_request.py assets/reproduction_request.example.json
```

[请求校验器](scripts/validate_request.py)检查必要字段、可选自定义层及导出参数，退出码 2 表示声明或文件有误。权限、输入是否充足、依赖是否可用仍需核实。可沿用用户指定的依赖文件、现有解释器或明确委托的推导方案。

## 组织独立入口

阅读项目说明和分析记录，明确分组、单位、公式、输入版本和固定上游产物。代码与数据使用相对路径，外部资源显式传参。复用已验证的分析方法，给改动另存版本。

| 层级 | 最小输入 | 可观察的交付 |
| --- | --- | --- |
| raw_to_features | 原始测量、必要标定、固定上游输入 | 特征表、字段字典及来源记录 |
| features_to_statistics | 可直接读取的特征表和实验单位 | 每个实验的样本汇总、效应与适用的统计检验 |
| statistics_to_figures | 统计表及所需样本汇总、图例与单位 | 可单独重画和导出图件的 Notebook |

需要确定交接字段、检验口径和比对方式时，查看[分层与验收](references/layers-and-validation.md)。把核心转换与关键参数写在 Notebook 中。统计与绘图可共用一个 Notebook，但要能分开执行。稳定函数放在包内模块，避免依赖内核中偶然残留的状态。

打包环境、交互控件和图件时使用[环境与导出约定](references/environments-and-export.md)。Matplotlib 可复用[导出模块](assets/figure_export.py)，支持选择 SVG、PNG、PDF、DPI 和 PDF 图册。单独重画时读取交接表。导出单元格应可重复执行，不触发特征提取。

## 验收与交付

将所需输入和程序复制到新路径，用干净内核分别运行各入口。确认下游无需读取未交付的上游数据。先核对代表性样本，再在授权范围内完整复算。比较行数、稳定标识、单位、缺失值、分组及关键数值，记录容差、失败原因和参考数据版本。检查图件尺寸、单位、标注与实际格式。交互回调、内核启动和迁移分别报告已测范围。

交付时附所需数据、Notebook、计算与导出模块、依赖材料、清单、运行记录和使用说明。写清固定上游数据、各入口的必要输入、执行顺序、参数、重算结果、差异及未核实的环境。分发前排除个人路径与无关数据，列明外部依赖来源和再分发条件。

[合成电压计示范](references/meter-demo.md)展示三个入口和人工可复算的验收值。用[示例生成器](scripts/create_demo.py)建立独立目录，再通过下列命令验证请求及分层行为。

```sh
python scripts/create_demo.py meter-demo
python -m unittest discover -s tests -p "test_*.py"
```

生成器与请求校验器仅使用标准库。真实渲染测试需要 Matplotlib 和 Pillow，环境中缺包时该组测试会标为跳过。
