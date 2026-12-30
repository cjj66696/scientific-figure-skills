# 输入约定

所有文件使用 UTF-8。建议直接复制 configs 与 assets 两个目录，在副本中修改。可用任意输出目录，每个配置文件名和输出名在同一输出目录内应唯一。配置文件名决定清单的名字，例如 fork.manifest.json 和 fork.qc.json。用相同配置重新绘图会替换指定文件，历史版本请另存。

## 图种

配置的 outputs 是输出名到图种的映射，文件名只使用英文、数字、下划线、连字符。energy 为能量图，geometry 为两个结构的对照，combined 为同一组数据的上下两面板，mechanism 为独立的催化循环。只保留所需的键值对即可。geometry 和 combined 都需要 energy 对象，model.id 必须能在对应 CSV 找到。03 为单独的教学反应，与 01、02、04 的模型无关。

## 自由能

- CSV 列为 id,label,kind,x,G,dock。id 由英文字母开头且唯一，label 是显示名。kind 为 min 或 ts。x 是 0–1 的布局位置，同一条路径必须递增，横轴没有动力学含义。G 使用全图同一个热力学基准，单位由 unit 指定为 kcal/mol 或 kJ/mol，程序不替你转换。每个值显示 1 位小数，验收按未四舍五入的坐标反算。dock 取 above、below 或 split，把编号和数值移到台阶上、下或两侧。
- limits 和 ticks 为能量轴的范围与刻度。level_pt 是台阶长度。reference 指向 G 为 0 的状态，原文零点在所选区间外时用 null 并填 reference_note。不要为了排版而改 G。相近的路径可把 dock 一上一下，微调 x 或缩短 level_pt。复杂网络拆成若干相同标尺的剖面。
- paths 允许 1–2 条路径，每条有 name 和 states。两条路径使用同一 id 时共享能级或连接，同一水平坐标的不同结构要用不同 id。barriers 为 [极小值,TS] 对列表。difference 为两个 TS 的 ID，按第二项减第一项，须有同一前体。无比较时删除 difference。程序默认拒绝负局部能垒，确有依据时可显式加 allow_negative_barrier 为 true 并在图注说明原因。
- fork.csv 演示相同参照的两条支路，按第二条减第一条计算能垒差。relay.csv 使用四个不同局部参照，每段分别计算，未绘制的全局参照在图注中注明。这些数值均为人为构造的教学示例。
- 教学配置的 illustrative 为 true。各面板的 credit 须保留 Synthetic example。验收会检查 PDF 与 SVG 标记。切换至独立验证的自有数据时，替换全部相关说明、配置、坐标和数据，再将 illustrative 设为 false。不得用该操作去掉模拟例的标记。

## 坐标与局部结构

- XYZ 首行为原子数、次行为说明，后续严格为元素符号和 x y z 三列 Å。两文件同元素序列。先用所选公共原子对齐，再传入文件。脚本仅做共同旋转、正交投影与分别居中，没有自动配准或成键猜测。
- geometry.bonds 逐一列共价键。contacts 每项含 pair、kind 和 offset，kind 取 forming 或 breaking，offset 为距离文字相对投影中点的 [右移,下移]，单位 pt。晶体周期边界需先展开分子。两模型沿用相同键表，若需不同连接关系，请分开出图。
- angles 以度依次绕 x、y、z 旋转。scale_pt_A 是每 Å 投影长度对应的 pt，两个结构一起改。颜色来自 style.atoms，按元素增补。默认适合 2–4 类元素、1–3 处关键接触。大量旁观配体应先明确截取范围与原子映射，再建模。结构图显示球棍，未编码键级。
- 可改 geometry.credit。组合图也显示这行说明，默认教学数据会保留示意标识。图形变窄或增大字体后如 check 失败，请缩短文字、移位、拆分面板。

## 催化循环

- cycle.json 采用左上为原点、宽 510 pt 的设计坐标，横坐标按实际宽度缩放。节点 xy 给中心，label 为化学式，code 为下方编号，fragments 按 [dx,dy,名称,色序] 给周围基团，偏移单位 pt。Ph 展开为苯环，其他名称显示缩写。色序 0 为中性，1 和 2 为两个重点色。替换基团后手工检查配位构型和价态。
- edges 记录 from、to、kind、curve、label、at。curve 有四个坐标点，分别为起点、两控制点和终点。forward 画单箭头，reversible 画双向箭头，proposed 画虚线箭头。cycle 是按方向排列、不重复起点的闭环节点表。branches 中 in 与 out 代表进料和产物，箭头朝向由 curve 起终点决定，人工核对朝向。notes 为补充文字。
- style.json 的宽度为 mm，字体和线宽为 pt。推荐保持 180 mm 双栏。PNG 默认 600 dpi。SVG 保留文本，跨设备时应安装 DejaVu Sans 或以嵌入字体的 PDF 为准。使用其他字体时确认所有字形均可用。
