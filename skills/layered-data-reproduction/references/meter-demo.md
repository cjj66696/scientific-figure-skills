# 合成示范 · 两批电压计

本示范的读数、编号和换算参数完全虚构，演示逐层交接与复算。只在新目录创建文件。演示可用安装 Matplotlib 3.6 及以上版本的 Python 3.10+，交互执行另需能够启动此环境内核的 Jupyter 前端。测试图像需要 Pillow。

在技能目录运行下列命令。示例生成器只生成固定教学案例。实际项目按其选定的输入、算法和环境另行编写。

```sh
python scripts/validate_request.py assets/reproduction_request.example.json
python scripts/create_demo.py meter-demo
```

打开新建的 `meter-demo` 文件夹，用它作为各 Notebook 的工作目录。按编号依次运行，每次使用干净内核。首次运行前没有预置结果，生成后每份交接表也可以复制到另一位置。

| 入口 | 独立运行所需文件 | 预期结果 |
| --- | --- | --- |
| 01_features.ipynb | readings.csv | 12 次读数变为 6 台仪表各一行的 features.csv |
| 02_statistics.ipynb | features.csv | summary.csv，每批次一行 |
| 03_plot.ipynb | summary.csv 和 figure_export.py | figures 目录中的 SVG、PNG、PDF |

第一层按批次、仪表和读数编号检查重复。电压等于计数乘以 0.02 V，仪表偏差等于该仪表平均电压减额定值 2.00 V。A 批三台仪表偏差分别为 0.00、0.02、0.04 V，B 批为 0.08、0.10、0.12 V。每台仪表是一个统计单位。

第二层分别计算样本均值和样本标准差（分母 n−1）。A 批为 0.02 ± 0.02 V，B 批为 0.10 ± 0.02 V。B 减 A 的均值差为 0.08 V。误差线表示样本标准差。示例不作显著性检验。CSV 中数值按 9 位小数舍入，验收时允许 1e−9 V 的绝对差。

在第三层末格更改 FORMATS 和 DPI 后可直接重跑该格，同名导出会更新。使用新输出目录可保留两次结果。单图通过 FigureExporter.save 写入，多图可通过 pdf_book 生成 PDF。禁用 PDF 时 pdf_book 返回空值。

运行 `python -m unittest discover -s tests -p "test_*.py"` 会在临时目录生成案例并把各层代码单元交给独立 Python 进程执行。还会注入重复标识、无效格式等错误。测试只覆盖计算与文件导出，Jupyter 控件与目标内核需另行核验。
