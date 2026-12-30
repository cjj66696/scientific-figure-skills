---
name: four-figures
description: 选用独立的 Python 科研绘图模块，绘制或验收结构与性质、材料表征、组学、主动学习与调度、显微及功能表型、分子片段与生成评估。按实验选择 JSON，复建 SVG、PDF 和 PNG，检查数值、标定、文字边界和缺件。
---

# 逐实验绘图与复核

先核实数据出处、单位、比较对象和统计分母。只有截图时可做版式示例。保留示意标志，不从压缩图片还原原始数值，不把模型预测当作实验观测。一个 Figure 可按证据类型组合不同方法，避免把所有面板套进一种图式。

## 操作

在本技能目录执行以下命令。推荐 uv 和 Python 3.14，环境版本见 requirements.txt。已有独立 Python 环境可执行 `python -m pip install -r requirements.txt`，再用 `python run.py`。无需 GUI。随包验收应先 check 已交付的 build，避免覆盖证据。

```powershell
uv run --with-requirements requirements.txt python run.py check --out build
uv run --with-requirements requirements.txt python run.py render --out rebuilt
uv run --with-requirements requirements.txt python run.py check --out rebuilt
uv run --with-requirements requirements.txt python run.py test --out rebuilt
uv run --with-requirements requirements.txt python verify_cases.py --out rebuilt
```

在 render、check、test 中可用相同的 `--only acquisition schedule front` 选择特定方法。输入为 configs 中的同名 JSON。要替换数据，复制一个 JSON 到新的工作目录，保留 method、module，调整 title、width_mm、height_mm、data 和 style。图像路径相对配置文件，命令行参数相对工作目录。新配置在前两条绘图与检查命令均使用 `--config path/to/custom.json` 替换 --only。文件基名决定成图文件名。不同配置不要共用同一个文件基名与输出目录。

## 选图

- [构效、光谱和组学](scripts/omics.md) 使用 scatter、spectrum、embedding、landscape、volcano、enrichment、network。区分模型域、样品和批次，未校正概率不能当作 q。投影与自由能面从给定坐标和网格绘制。
- [预测、主动选择与计算成本](scripts/benchmark.md) 使用 flow、schema、table、heat、hist、interval、bars、curve、parity、space、front、acquisition、schedule。分别核实迭代时可见信息、冻结边界、目标方向和时间口径。
- [显微与表型](scripts/images.md) 使用 micro、volume、skeleton、trace、distribution、motion。原通道、物理标定和独立单位须保留，投影或局部特征不能直接代表完整实例。
- [分子片段与结构比较](scripts/fragment.md) 使用 structure、levels、grid、snapshots、stack、paired。核对原子映射、构象方向、能量参照、差值符号和输入结构。模型堆积未提供输运证据。

## 验收

独立审稿时先读每个 manifest.json，执行 check。所有报告须退出码 0、failed 为 0 并且 passed 等于实际请求数。按模板核对 SVG 坐标、像素或标签与配置，检查三种导出、PDF 嵌入字体、页面尺寸、文字框与输入哈希。test 包含八类预期失败，verify_cases.py 另对默认整套图验证特定输入和篡改。检查失败时找出原因，在新目录修正并重建。不要删掉校验器或篡改报告。

以印刷宽度和缩略图人工核对箭头起止、交叉、标尺、颜色含义和标记遮挡。检查实际单位、统计重复、盲测与流程证据。图件始终保留 ILLUSTRATIVE ONLY，真实数据仅用于带标志的校样。交付时给出原始配置、重建命令、图件、验收报告与尚缺证据。
