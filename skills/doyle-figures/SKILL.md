---
name: doyle-figures
description: 用 Python、JSON、CSV 和 XYZ 绘制或验收反应自由能剖面、成断键距离、过渡态结构对照、催化循环和组合图。适合替换参数后生成可编辑 SVG、矢量 PDF、600 dpi PNG、清单及自动验收报告。
---

# 化学机理与能量图

先确认图件用途、数据来源、物种对应、能量基准与单位。随包六幅图全部使用合成教学数据，带有 **Synthetic example** 标识。示例坐标由人工构造，无法用作计算结果或过渡态证据。技能沿用原有命令名称以保持兼容，由独立作者维护，无课题组或出版方背书。

## 快速运行

在本技能目录执行命令。推荐 Python 3.14 和 uv，依赖版本见 [requirements.txt](requirements.txt)。在已缓存这些依赖的环境中可以给 `uv run` 增加 `--offline`。也可以在独立虚拟环境中使用 `python -m pip install -r requirements.txt`，随后直接运行下面命令里的 `python` 部分。

```sh
uv run --no-project --with-requirements requirements.txt python -B run.py render --out build
uv run --no-project --with-requirements requirements.txt python -B run.py check --out build
uv run --no-project --with-requirements requirements.txt python -B run.py test
```

首次使用时先渲染。验收别人提供的成图时，先对已有交付目录运行 check，避免替换待查文件。test 仅在临时目录中写入测试用数据。离线包不包含成图。

| 入口 | 适用需求 | 示例输出 |
| --- | --- | --- |
| [demo.json](configs/demo.json) | 同一自由能面上的两条路径、配对构型及另一个独立的催化循环 | 01 能量图、02 结构图、03 循环、04 组合图 |
| [fork.json](configs/fork.json) | 同一初始状态的两种去向，比较有符号的局部能垒差 | 05 分支图 |
| [relay.json](configs/relay.json) | 连续四个步骤，各有局部参照，全局零点在图外 | 06 多步图 |

## 代入数据

1. 复制 configs 和 assets，保留两者的相对位置。使用唯一的配置文件名和输出名。绘图与验收都可加 `--config configs/fork.json` 只处理一例。命令中的路径相对工作目录，输入文件相对所属配置解析。
2. 依据 [参数说明](references/inputs.md) 替换 CSV、路径、参照、坐标和文字。能量图须明确是 kcal/mol 还是 kJ/mol。比较两个 TS 的能垒时，程序只接受共用前体。异参照的步骤可分别列出局部能垒。
3. 结构图要求两份 XYZ 已按同一骨架对齐，原子映射经过核对。利用 [排版指引](references/style.md) 设定统一投影及比例。循环图使用指定的中间体与转化方向，提出的步骤用虚线表达。
4. 只有所有教学输入都已换成经核实的独立数据，才可以更新 credit 和 illustrative。混合示例与实测数据时，分别标清每个面板的来源与限制。
5. 用新目录重建并重新执行 check。按 [人工核对表](references/review.md) 检查图形和科学语义。对外发送前检查输入文件名、来源文本及所含数据是否适合公开。

## 交付与验收

每组配置产生独立的 `*.manifest.json` 清单，check 写入同名的 `*.qc.json` 报告。要求命令成功且所有报告的 passed 为 true。验收失败时，先检查坐标、物种、输入文件或排版改动，修复源数据后重建。保留清单与验收结果、输入副本、环境版本、复现命令及人工复核记录。自动程序只检验输入和图件的一致性，计算收敛、化学可行性、数据出处及机制结论须另行核实。
