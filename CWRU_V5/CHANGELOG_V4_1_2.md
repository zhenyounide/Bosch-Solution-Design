# V4.1.2 更新说明

## 本次修改
- Power BI `monitoring.csv` 现在导出 train、validation、test 三个数据集的全部窗口预测结果。
- `equipment_info.csv` 现在导出全部原始记录，不再只导出测试集记录。
- `diagnosis_results.csv` 保存全部窗口预测；`test_diagnosis.csv` 仍然只保存测试集预测。
- `model_metrics.csv` 仍然只报告独立测试集指标；`algorithm_comparison.csv` 仍然只用于验证集模型比较。
- 新增 `prediction_scope`，明确区分训练内预测、验证集预测和独立测试集预测。
- Power BI 导出不再因旧 CSV 字段表头不同而拒绝升级，会按新字段结构更新 CSV。

## 使用步骤
1. 解压本软件到一个新文件夹，不要覆盖旧版工程。
2. 按原来的方法选择 CWRU 原始数据目录和正常基线采样率。
3. 将 Power BI CSV 输出目录设为当前新版软件的 `powerBI` 文件夹。
4. 运行完整流程。程序会重新训练模型并生成三个数据集的预测结果。
5. 打开现有 PBIX，选择“主页 → 刷新”。
6. 数据集切片器请使用 `monitoring` 表中的“数据集”字段；应出现训练集、验证集、测试集。全选即显示全部窗口。

## 结果解释
- 训练集：训练内预测，不能用于证明模型泛化性能。
- 验证集：用于算法/参数选择，不是最终测试成绩。
- 测试集：独立测试结果，最终性能指标只以该集合为准。
- 当前切片器只筛选 `monitoring` 表中的窗口诊断图表。测试集性能指标卡/算法比较表仍分别代表测试集指标/验证集比较，不应随窗口数据集切片器改变。

自动化测试：`python -m unittest discover -s tests -v`，本次 2 项测试通过。
