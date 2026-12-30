"""Create three separate, output-free teaching notebooks in a new folder."""
import argparse
import json
from pathlib import Path
import shutil

ASSETS = Path(__file__).resolve().parents[1] / "assets"
READINGS = """batch,meter,reading,count
A,A1,1,99
A,A1,2,101
A,A2,1,100
A,A2,2,102
A,A3,1,101
A,A3,2,103
B,B1,1,103
B,B1,2,105
B,B2,1,104
B,B2,2,106
B,B3,1,105
B,B3,2,107
"""

LOAD = """import csv
import math
from pathlib import Path
from collections import defaultdict
from statistics import mean, stdev

def read_rows(filename, fields):
    with Path(filename).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError('Unexpected columns')
        rows = list(reader)
    if not rows or any(None in row or not all(v and v.strip() for v in row.values()) for row in rows):
        raise ValueError('Empty rows, missing values or extra columns')
    return rows

def write_rows(filename, fields, rows):
    path = Path(filename)
    tmp = path.with_suffix('.tmp')
    with tmp.open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)
    tmp.replace(path)
"""

FEATURES = """measurements = read_rows(INPUT, ['batch', 'meter', 'reading', 'count'])
groups = defaultdict(list)
seen = set()
for row in measurements:
    unit = (row['batch'], row['meter'])
    key = (*unit, row['reading'])
    if key in seen:
        raise ValueError('Repeated measurement ID')
    seen.add(key)
    voltage = float(row['count']) * VOLTS_PER_COUNT
    if not math.isfinite(voltage):
        raise ValueError('Non-finite voltage')
    groups[unit].append(voltage)
features = [(b, m, len(v), round(mean(v) - NOMINAL_V, 9))
            for (b, m), v in sorted(groups.items())]
write_rows(OUTPUT, ['batch', 'meter', 'n_reads', 'bias_v'], features)
print('Independent meters:', len(features))"""

STATS = """features = read_rows(INPUT, ['batch', 'meter', 'n_reads', 'bias_v'])
by_batch = defaultdict(list)
seen = set()
for row in features:
    key = (row['batch'], row['meter'])
    bias = float(row['bias_v'])
    if key in seen or int(row['n_reads']) < 1 or not math.isfinite(bias):
        raise ValueError('Invalid or duplicated meter')
    seen.add(key)
    by_batch[key[0]].append(bias)
if any(len(values) < 2 for values in by_batch.values()):
    raise ValueError('Sample SD requires at least two meters per batch')
summary = [(batch, len(v), round(mean(v), 9), round(stdev(v), 9))
           for batch, v in sorted(by_batch.items())]
write_rows(OUTPUT, ['batch', 'n_meters', 'mean_bias_v', 'sd_bias_v'], summary)
print(summary)"""

PLOT = """import matplotlib.pyplot as plt
from figure_export import FigureExporter
rows = read_rows(INPUT, ['batch', 'n_meters', 'mean_bias_v', 'sd_bias_v'])
labels = [row['batch'] for row in rows]
means = [float(row['mean_bias_v']) for row in rows]
errors = [float(row['sd_bias_v']) for row in rows]
if (len(set(labels)) != len(labels) or any(int(r['n_meters']) < 2 for r in rows)
        or not all(map(math.isfinite, means + errors)) or min(errors) < 0):
    raise ValueError('Invalid summary')
fig, ax = plt.subplots(figsize=(5, 3.4), layout='constrained')
ax.errorbar(labels, means, yerr=errors, fmt='o', color='#016A77', capsize=5)
ax.axhline(0, color='#777777', lw=0.7)
ax.set(xlabel='Batch', ylabel='Signed bias (V)', title='Synthetic meters | Mean and sample SD')
plt.show()"""


def write_notebook(root, name, intro, *cells):
    content = [{"cell_type": "markdown", "metadata": {}, "source": intro}]
    for source in cells:
        content.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                        "outputs": [], "source": source})
    nb = {"nbformat": 4, "nbformat_minor": 4, "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}
    }, "cells": content}
    (root / name).write_text(json.dumps(nb, indent=2, ensure_ascii=False), encoding="utf-8")


def create(root):
    root.mkdir(parents=True, exist_ok=False)
    spec = json.loads((ASSETS / "reproduction_request.example.json").read_text(encoding="utf-8"))
    shutil.copyfile(ASSETS / "reproduction_request.example.json", root / "reproduction_spec.json")
    shutil.copyfile(ASSETS / "figure_export.py", root / "figure_export.py")
    (root / "readings.csv").write_text(READINGS, encoding="utf-8")
    write_notebook(root, "01_features.ipynb", "# 合成读数转特征\n按仪表汇总，以平均读数减额定电压。",
                   "INPUT = 'readings.csv'\nOUTPUT = 'features.csv'\nVOLTS_PER_COUNT = 0.02\nNOMINAL_V = 2.0",
                   LOAD, FEATURES)
    write_notebook(root, "02_statistics.ipynb", "# 统计\n每台仪表贡献一个偏差值，按批次报告均值和样本标准差。",
                   "INPUT = 'features.csv'\nOUTPUT = 'summary.csv'", LOAD, STATS)
    export = spec["figure_export"]
    write_notebook(root, "03_plot.ipynb", "# 图件\n修改末格的格式和分辨率即可重导，合成案例仅供演示。",
                   "INPUT = 'summary.csv'\nOUTPUT = 'figures'", LOAD, PLOT,
                   f"FORMATS = {export['formats']!r}\nDPI = {export['dpi']}\n"
                   "paths = FigureExporter(OUTPUT, FORMATS, DPI).save(fig, 'meter-bias')\nprint(paths)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New demo folder")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new directory to preserve previous runs.")
    create(args.output)
    print("Created 3 teaching notebooks. Run 01, 02, 03 from the demo folder.")
