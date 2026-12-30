# Scientific Figure Skills

Five reusable workflows for scientific figures, reproducible analysis and evidence review. All examples use synthetic data.

5 个技能可独立选用。打开下表中的使用说明，将需要的整个技能文件夹复制到支持 SKILL.md 的技能目录。保留子目录和同级资源。单独复用某项时，依赖和工作目录以对应技能的说明为准。

## 选用技能

| 使用场景 | 入口 | 可直接尝试的功能 |
| --- | --- | --- |
| 评阅论文或研究提案 | [ai4s-innovation-review](skills/ai4s-innovation-review/SKILL.md) | 按五维量表核对证据与加权分数。缺少证据时保留待评维度。 |
| 分层复现实验分析 | [layered-data-reproduction](skills/layered-data-reproduction/SKILL.md) | 生成三份教学 Notebook，从模拟电压计读数、特征表或统计表独立进入。 |
| 对照反应路径和能量 | [doyle-figures](skills/doyle-figures/SKILL.md) | 三套合成示例，涵盖六页能量、结构和机理图。按配置导出 SVG、PDF 和 600 dpi PNG。 |
| 按实验类型选择图表 | [four-figures](skills/four-figures/SKILL.md) | 32 种图法，涵盖表征、模型评测、显微示意和调度，附带示例图和反例验收。 |
| 将明确的绘图反馈转为参数 | [figure-taste](skills/figure-taste/SKILL.md) | 按用途和图型解析合成反馈。可检查使用的参数，指出冲突和缺少证据的选项。 |

![Synthetic examples](skills/four-figures/build/landscape.png)

## 快速试用

在仓库根目录操作。推荐使用独立 Python 环境。校验清单记录了分发时的文件内容。运行后添加的临时文件不参与比对。

~~~sh
python -B verify_bundle.py
python -B -X utf8 skills/ai4s-innovation-review/scripts/score.py skills/ai4s-innovation-review/assets/review.example.json
python -B -X utf8 skills/figure-taste/scripts/preferences.py skills/figure-taste/assets/example.json --check skills/figure-taste/assets/proposal.json
~~~

合成评阅记录的加权分数应为 2.25。偏好示例应返回 matched。检查偏好参数后仍需查看导出图件，核对遮挡、图例、单位和颜色语义。

## 自动验收

基础检查使用 Python 3.11 或更新版本。

~~~sh
python -B -X utf8 -m unittest discover -s tests -v
python -B -X utf8 -m unittest discover -s skills/ai4s-innovation-review/tests -v
python -B -X utf8 skills/figure-taste/scripts/selftest.py
~~~

图形相关测试可使用 uv 和 Python 3.14。以下命令从根目录发起，已有依赖缓存时可给 uv run 加 --offline。两个绘图技能各有独立的 requirements.txt。分层演示与绘图包的 Matplotlib、Pillow 版本兼容，可共用测试环境。交互运行 Notebook 还需要可用的 Jupyter 内核。

~~~sh
uv run --no-project --with-requirements skills/four-figures/requirements.txt python -B -X utf8 -m unittest discover -s skills/layered-data-reproduction/tests -v
uv run --no-project --with-requirements skills/doyle-figures/requirements.txt python -B -X utf8 skills/doyle-figures/run.py render --out rebuilt/energy
uv run --no-project --with-requirements skills/doyle-figures/requirements.txt python -B -X utf8 skills/doyle-figures/run.py check --out rebuilt/energy
uv run --no-project --with-requirements skills/doyle-figures/requirements.txt python -B -X utf8 skills/doyle-figures/run.py test
uv run --no-project --with-requirements skills/four-figures/requirements.txt python -B -X utf8 skills/four-figures/run.py check --out skills/four-figures/build
uv run --no-project --with-requirements skills/four-figures/requirements.txt python -B -X utf8 skills/four-figures/run.py render --out rebuilt/plots
uv run --no-project --with-requirements skills/four-figures/requirements.txt python -B -X utf8 skills/four-figures/run.py test --out rebuilt/plots
uv run --no-project --with-requirements skills/four-figures/requirements.txt python -B -X utf8 skills/four-figures/verify_cases.py --out rebuilt/plots
~~~

## 使用边界

绘图、偏好和复现样例均为合成数据。图件检查可验证指定数值、图形与配置的一致性，科学解释和实验质量仍需人工核对。请将自己的数据、配置和运行记录保存在独立工作目录。
