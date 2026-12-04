"""流程编排：先审计，再拟合，再独立测试，最后发布包含三个数据集的看板数据。"""
import pandas as pd
from .data_loader import load_records
from .dataset_split import split_records
from .features import extract_features
from .preprocessing import preprocess
from .model_training import train_and_evaluate
from .audit import audit_split

def run(root, out, log, normal_fs, powerbi_out):
    """执行一次完整离线实验，失败时不发布新的看板数据。"""
    out.mkdir(parents=True, exist_ok=True)

    def save(df, name):
        df.to_csv(out / name, index=False, encoding='utf-8-sig')
    meta, windows = load_records(root, normal_fs, save)
    meta = split_records(meta)
    save(meta, 'dataset_split.csv')
    save(meta, 'equipment_info.csv')
    log(f'有效原始记录 {len(meta)}；开始特征提取')
    df, cols = extract_features(meta, windows)
    audit_split(meta, df, out, save)
    log('分组与窗口审计通过')
    X, selected = preprocess(df, cols, out, save)
    diag, metrics, comparisons, errors, importance = train_and_evaluate(df, X, selected, out, log)
    save(diag, 'diagnosis_results.csv')
    save(diag.loc[diag.split.eq('test')].copy(), 'test_diagnosis.csv')
    save(pd.DataFrame(metrics), 'model_metrics.csv')
    save(pd.DataFrame(comparisons), 'algorithm_comparison.csv')
    save(pd.DataFrame(comparisons), 'validation_metrics.csv')
    # 独立二分类与四分类可能不一致，单独记录，不修改预测。
    conflicts = diag.loc[diag.binary_pred.eq('Normal').ne(diag.fault_pred.eq('Normal'))]
    save(conflicts, 'prediction_conflicts.csv')
    save(pd.DataFrame(importance), 'feature_importance.csv')
    save(pd.DataFrame(errors, columns=['task', 'sample_id', 'load_hp', 'actual', 'predicted']), 'error_analysis.csv')
    alerts = diag[diag.binary_pred.eq('Abnormal')][['sample_id', 'source_file']].copy()
    alerts['status'] = '模拟待确认'
    alerts['action'] = '检查轴承振动'
    save(alerts, 'maintenance_events.csv')
    (out / 'validation_report.md').write_text('# 模型效果验证与分析\n\n' + pd.DataFrame(metrics).to_string(index=False) + '\n\n误判窗口见 error_analysis.csv。按原始记录划分，实际比例见 equipment_info.csv。严重程度指标在真实故障测试窗口上独立计算；看板按二分类门控，冲突见 prediction_conflicts.csv。不同负载可能来自同一物理轴承，不能证明跨轴承泛化。离线回放不是实时监测或寿命预测。', encoding='utf-8')
    from export_bi import export
    export(df, diag, meta, metrics, comparisons, powerbi_out)
    log('Power BI 数据导出完成：' + str(powerbi_out))
    log('完成：' + str(out))
