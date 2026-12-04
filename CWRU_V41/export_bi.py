from pathlib import Path
import pandas as pd
import tempfile

def export(df, diag, meta, metrics, comparisons, target):
    if df.empty or diag.empty or meta.empty:
        raise ValueError("Power BI 导出数据不能为空")
    if set(diag.split) != {'train', 'validation', 'test'}:
        raise ValueError("诊断结果必须同时包含 train、validation、test")
    if set(df.sample_id) != set(diag.sample_id):
        raise ValueError("全量特征与全量诊断窗口不一致")
    if set(meta.source_file) != set(diag.source_file):
        raise ValueError("原始记录清单与诊断结果来源不一致")
    # 同一原始文件只能属于一个数据集，且窗口必须继承该分组。
    source_splits = meta.groupby('source_file').split.nunique()
    if (source_splits > 1).any():
        raise ValueError("原始文件跨数据集，拒绝导出")
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    m = df.merge(diag[['sample_id', 'binary_pred', 'fault_pred', 'severity_pred', 'prediction_scope']], on='sample_id', validate='one_to_one')
    faults = {'Normal': '正常', 'Inner_Race': '内圈', 'Outer_Race': '外圈', 'Ball': '滚动体'}
    levels = {'Mild': '轻度', 'Moderate': '中度', 'Severe': '重度'}
    m['诊断状态'] = m.binary_pred.map({'Normal': '正常', 'Abnormal': '异常'})
    m['预测故障'] = m.fault_pred.map(faults)
    m['真实故障'] = m.fault_true.map(faults)
    m['预测等级'] = m.severity_pred.map(levels)
    m.loc[m.binary_pred.eq('Normal'), '预测等级'] = '正常'
    m['真实等级'] = m.severity_true.map(levels)
    m.loc[m.fault_true.eq('Normal'), '真实等级'] = '正常'
    m['工况'] = m.load_hp.astype(str) + 'HP'
    m['预警'] = m['预测等级'].map({'正常': '正常', '轻度': '黄色预警', '中度': '橙色预警', '重度': '红色预警'})
    m['数据集'] = m.split.map({'train': '训练集', 'validation': '验证集', 'test': '测试集'})
    m['故障分类正确'] = m.fault_pred.eq(m.fault_true).astype(int)
    # monitoring/equipment_info 含三个集合；性能指标仍只代表独立测试集。
    tables = {'monitoring.csv': m, 'equipment_info.csv': meta, 'model_metrics.csv': pd.DataFrame(metrics), 'algorithm_comparison.csv': pd.DataFrame(comparisons)}
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        for name, table in tables.items():
            # 允许升级旧版 CSV：新版本增加 prediction_scope 等字段时直接更新表头。
            table.to_csv(Path(tmp) / name, index=False, encoding='utf-8-sig')
        for name in tables:
            (Path(tmp) / name).replace(target / name)
