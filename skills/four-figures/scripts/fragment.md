# 化学片段与配对图

配置路径相对于命令当前目录。快照图片在配置所在目录解析。所有演示数据及结构为示意。导出图保留矢量连接线和标签，导入的快照维持原始宽高比。

| 方法 | 编辑入口 | 人工核对 |
|---|---|---|
| structure | cards 的 atoms 保存 id、element、xy、part，bonds 保存原子 ID 与 single、double 或 contact，sites 保存被指向原子、注释和图内偏移 | 固定片段编号保持一致，重组箭头和键号与原图吻合。二维坐标为绘图位置。 |
| grid | 4–8 个 cards，同结构图的输入，按顺序排两行 | 图名需要结合实际纳入筛选条件，留白区域仅用于版式。 |
| snapshots | 3–7 个 cards，每格用 graph 或 image，image 由 Pillow 读 PNG/JPG 等，保持宽高比 | 同一实验的构象提前用相同视角、视野和比例导图。程序只检查图像能读及比例，图片内的比例尺和坐标仍需人工核实。 |
| levels | limits、reference 和 unit 定义共同尺度。groups.states 给 energy、occupied 和名称 | 核实参考态、单位、能量零点与占据方式。一组内能级标签相隔至少为纵轴的 9%，密集时改分面。 |
| stack | states.layers 按上升高度列出 [x,y,z]，所有堆积共用 azimuth、tilt | 教学的平面层块没有结构优化、能垒和输运数值。真实体系输入需考虑一致的晶格和观察方向。 |
| paired | pairs 每行给 before、after、label、id，固定 limits 及 unit | 右列显示 after − before。核对配对 ID、差值方向、单位与聚合层级。两个符号重合时表示两值相等。 |

style 可改颜色和描边pt。建议打印宽度 160–180 mm。图形元件落点从配置确定。验收会从 SVG 读取卡片范围、ATOM 标记、键端点、能级、配对差值或层块坐标归证。佚失图片、重复 ID、错键、共址、能量超范围和非法层高会在渲染前报错。

