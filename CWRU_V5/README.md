# CWRU V5（算法 V4.1.2） 设备预测性维护离线原型

本工程包含实际运行CSV、模型、PBIX及docs项目文档。原始MAT数据不随包提供。

## 运行
Windows Python 3.10/3.11：`python -m pip install -r requirements.txt`，然后 `python main.py`。选择含0HP–3HP的原始数据目录，确认正常基线48kHz，运行全部流程。输出至results_v41及powerBI。已有CSV可直接用于看板，无需重新训练。

## 看板
打开powerBI中的PBIX，修改四张CSV的数据源路径并刷新。参阅 docs/02_PowerBI看板使用说明.md 查看页面功能及验收基准。

## 统计口径
monitoring.csv为全量2331窗口；训练1151、验证590、测试590。model_metrics.csv仅测试集；algorithm_comparison.csv仅验证集。严重程度仅真实故障窗口。训练内预测不是泛化性能。

## 测试
`python -m unittest discover -s tests -v`。本次复核两项测试通过；未重新训练原始MAT。build.bat为Windows打包入口，需本地验证。

## 目录
core：数据读取、分组、审计、特征、预处理、训练及流程；ui：界面；tests：测试；results_v41：模型和结果；powerBI：数据和报表；docs：算法与看板使用说明。

当前为离线原型，不是实时监控或寿命预测。
