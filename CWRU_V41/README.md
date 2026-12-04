# CWRU V4.1.1 独立版（不依赖 V3.1 / V4.0）

## 重要说明
本工程可以独立放在一个全新的文件夹中运行，不需要调用、读取或覆盖 V3.1/V4.0 的任何文件。
Power BI 报表也可以直接保存在本工程自己的 `powerBI` 文件夹中。随包提供的 CSV 是字段模板；请将你在 Power BI Desktop 中制作并保存的 `.pbix` 文件复制到该文件夹。

## 推荐目录
```text
CWRU_V41/
├── main.py
├── diagnosis_core.py
├── core/
├── ui/
├── tests/
├── powerBI/
│   ├── 你的设备预测性维护平台.pbix  # 将自己的报表复制到这里
│   ├── monitoring.csv              # 程序自动生成/更新
│   ├── equipment_info.csv          # 程序自动生成/更新
│   ├── model_metrics.csv           # 程序自动生成/更新
│   └── algorithm_comparison.csv    # 程序自动生成/更新
├── results_v41/                    # 程序运行后自动生成
├── requirements.txt
└── build.bat
```

## Windows 使用
1. 将整个 `CWRU_V41` 文件夹放到新的位置，例如 `D:\CWRU_V41`。不需要保留 V3.1/V4.0 文件夹。
2. 将已有的 Power BI `.pbix` 文件复制到 `CWRU_V41\powerBI\`。这只是把报表文件保存到新工程目录，不需要使用旧版本目录。若尚无 PBIX，也可以先运行算法，之后再用 Power BI Desktop 从这些 CSV 建立新报表并保存到此处。
3. 使用 Python 3.10/3.11，在该文件夹打开终端，执行：
   `python -m pip install -r requirements.txt`
4. 执行 `python main.py`。
5. 选择原始 CWRU 数据目录（沿用代码支持的 0HP–3HP 目录及文件命名规则），核实正常基线采样率。
6. `Power BI CSV目录` 默认是本工程自己的 `powerBI` 文件夹，保持默认即可。`Power BI 报表` 若已放入该目录会自动选中；否则点击浏览选择你复制进来的 PBIX。
7. 点击“一键运行全部流程”。完成后打开本工程的 PBIX，在 Power BI Desktop 中点击“主页 → 刷新”。

## V4.1.2 数据集切换说明
- `monitoring.csv` 包含全部窗口（train/validation/test），字段“数据集”可用于 Power BI 切片器。
- `equipment_info.csv` 包含全部原始记录及 split。
- `diagnosis_results.csv` 包含全部窗口预测；`test_diagnosis.csv` 仍只包含独立测试集预测。
- `model_metrics.csv` 仍只报告测试集最终指标；`algorithm_comparison.csv` 仍报告验证集模型选择结果。
- 训练集预测是模型对训练样本的训练内预测，不能当作泛化性能；验证集用于选型，测试集只用于最终评价。

## 数据口径与审计
- 按原始试验文件分组划分训练/验证/测试集；同一原始文件的窗口不得跨集合。
- 特征筛选及标准化拟合仅使用训练集；模型选择使用验证集；最终指标使用测试集。
- Power BI 的 `monitoring.csv` 和 `equipment_info.csv` 发布训练、验证、测试三个数据集，供“数据集”切片器切换；训练集预测为训练内预测，验证集预测用于模型选择，测试集预测用于最终独立评价。
- `model_metrics.csv` 仍然只包含测试集性能指标；`algorithm_comparison.csv` 是验证集模型选择指标，两者含义不同。
- `results_v41` 保留全量特征、划分审计和实验记录。全量特征不等于全量测试预测。
- 正常样本在看板展示字段中显示“正常”；原始严重度标签仍按模型任务口径保存。
- 原始文件分组不证明跨物理轴承泛化；完整文件哈希不能发现所有近似/部分重叠信号。
- 当前为离线诊断回放，不是实时监测或寿命预测。测试集不应用于反复调参。

## 代码模块
- `main.py`：软件入口。
- `ui/main_window.py`：界面、路径选择、进度及日志。
- `core/data_loader.py`：MAT 文件读取、标签及通道检查。
- `core/dataset_split.py`：按原始记录分组划分。
- `core/audit.py`：数据集交叉、窗口及划分审计。
- `core/features.py`：信号窗口和特征提取。
- `core/preprocessing.py`：训练集特征筛选和标准化。
- `core/model_training.py`：模型训练、验证集选型、测试集评价。
- `core/pipeline.py`：流程调度。
- `export_bi.py`：全数据集诊断结果导出及数据集标签转换。

## 测试与打包
运行自动化测试：
`python -m unittest discover -s tests -v`

Windows 打包：双击 `build.bat`。打包后的 EXE 与数据、模型输出仍需按实际部署目录配置；Power BI Desktop 仍需单独安装。合成数据测试通过不代表真实 CWRU 数据性能已验证。真实数据运行、PBIX 刷新和 Windows 打包需在你的电脑上验收。
