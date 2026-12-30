# 预测、筛选与成本图

所有值在 configs/<方法名>.json 内明示。width_mm、height_mm 是最终物理尺寸。默认文字为 DejaVu Sans，样例的 style.colors、stroke_pt 与 label_pt 可调。图形复用出版物中的阅读顺序，具体数值为教学数据。替换输入后须先绘图再验收，不要裁切错误来通过检测。

| 方法 | 关键字段和核对点 |
|---|---|
| flow | nodes、notes 一一对应，2–6 个节点。feedback 有文字时才画回路，单向流程设为空串。图上步骤是说明性顺序，未执行任何选样或训练。 |
| schema | 三个 labels、中央四个 middle 标签，左和右为相等长度的轮廓值。三栏顶底对齐，中央示意较宽。 |
| table | columns 和 rows。首列键不重复，每行列数相同，null 显示 NA，严禁用零代替没有测量。 |
| heat | 行列索引等长对应 matrix，null 显示灰格，imputed 为零起算行列对。色阶范围 limits 必须覆盖全部有限值。两端颜色与中点色分别由 colors 的第 1、2、3 项控制。 |
| hist | 显式递增 edges 和各组原始 values，计数分箱最后一箱含右端点。所有数值都须入箱，未完成样本应先标识删失口径。 |
| interval | values 为点估计，lower / upper 是区间端点。带入真实数据时修改 interval_label，区分标准差、置信区间和预测区间。 |
| bars | labels 与 values 等长，limits 必须含零线。正负号定义由轴标题给出。不同分母的计数不可加总。 |
| curve | 同一横坐标 x，1–3 组 series 提供 name 和 y。limits 为 x 最小、最大、y 最小、最大。轴框为 4∶3。每个预算坐标都要有真实记录。比较时间、次数与核时时分别传入对应 x 与单位。 |
| parity | series 每组独立给 x、y，limits 两轴范围必须一致。单位和对象需匹配，明确区分训练与外部验证。 |
| space | items 每条为 [唯一键, 类别, x, y, 是否选中]，2D 投影由用户提供，支持 1–3 个 families。圆圈指示选中，未执行降维。 |
| front | points 为双目标坐标，directions 分别为 min 或 max。至少一个目标严格更好且其余不差才构成支配。重复目标点可重合。模板不计算超体积。 |
| acquisition | 给 x、mean、sd、utility 及 observed 的零基索引和 observed_y。上方是模型均值 ±1 SD，下方给预先算好的效用。移除已观测点后选择效用最高的位置，同分取首项。该示意不实施真实实验。 |
| schedule | 每条 tasks 为 [零基泳道号, 开始小时, 结束小时, 分配核数]，时钟从 0 起。同泳道不可重叠。按 cut 截断已消耗的时长乘核数后相加。浅色为事后可见的后段，仅用于回顾，不得用作决策输入。 |

图面变化较大时先运行 check。共用范围只能用于量纲和定义一致的比较。文字框、标记是否与线段相撞、记录缺失的科学处理和独立性仍需人工审核。
