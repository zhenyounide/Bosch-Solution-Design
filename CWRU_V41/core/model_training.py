"""候选模型训练、验证集选型及各数据集预测。"""
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, precision_recall_fscore_support


def train_and_evaluate(df, X, selected, out, log):
    """训练集拟合、验证集选型；冻结模型后预测全部集合，测试指标只算测试集。"""
    tr = df.split.eq('train')
    va = df.split.eq('validation')
    te = df.split.eq('test')
    # 全量诊断表保留所有窗口及 split，供筛选/追溯；测试指标仍只用 test。
    diag = df[['sample_id', 'source_file', 'load_hp', 'split', 'fault_true', 'severity_true']].copy()
    metrics, comparisons, errors, importance = [], [], [], []

    tasks = [
        ('binary', df.fault_true.map(lambda x: 'Normal' if x == 'Normal' else 'Abnormal')),
        ('fault', df.fault_true),
        ('severity', df.severity_true),
    ]
    for task, y in tasks:
        valid = y.notna()
        train, val, test = tr & valid, va & valid, te & valid
        if not train.any() or not val.any() or not test.any():
            raise ValueError(f'{task} 任务的训练/验证/测试样本不完整，无法安全训练和评价')
        best, score, bestname = None, -1, None
        candidates = [
            (f'RF_depth_{d}', RandomForestClassifier(n_estimators=200, max_depth=d,
             class_weight='balanced_subsample', random_state=42, n_jobs=1))
            for d in [None, 12]
        ] + [(f'SVM_C_{c}', SVC(C=c, class_weight='balanced')) for c in [1, 10]]

        for name, model in candidates:
            model.fit(X[train], y[train])
            val_pred = model.predict(X[val])
            labels = sorted(y[train].unique())
            f1 = precision_recall_fscore_support(y[val], val_pred, labels=labels,
                    average='macro', zero_division=0)[2]
            comparisons.append(dict(task=task, model=name, validation_macro_f1=f1))
            if f1 > score:
                best, score, bestname = model, f1, name
            if hasattr(model, 'feature_importances_'):
                importance.extend(dict(task=task, model=name, feature=c, importance=v)
                                   for c, v in zip(selected, model.feature_importances_))

        # 模型和参数已经由训练/验证集确定；此处对三个集合统一推理。
        joblib.dump(best, out / f'{task}.joblib')
        all_pred = pd.Series(index=df.index, dtype=object)
        all_pred.loc[valid] = best.predict(X[valid])
        diag[task + '_pred'] = all_pred

        # 仅测试集用于最终性能指标、混淆矩阵、分类报告和错误分析。
        test_pred = all_pred.loc[test]
        for hp in ['all', 0, 1, 2, 3]:
            mask = test if hp == 'all' else test & df.load_hp.eq(hp)
            if not mask.any():
                continue
            p, r, f, _ = precision_recall_fscore_support(y[mask], all_pred.loc[mask],
                    average='macro', zero_division=0)
            metrics.append(dict(task=task, model=bestname, load_hp=hp,
                accuracy=accuracy_score(y[mask], all_pred.loc[mask]),
                precision_macro=p, recall_macro=r, macro_f1=f, n=int(mask.sum())))

        labels = sorted(y[valid].unique())
        pd.DataFrame(confusion_matrix(y[test], test_pred, labels=labels),
                     index=labels, columns=labels).to_csv(out / f'{task}_confusion_matrix.csv', encoding='utf-8-sig')
        pd.DataFrame(classification_report(y[test], test_pred, output_dict=True,
                     zero_division=0)).T.to_csv(out / f'{task}_classification_report.csv', encoding='utf-8-sig')
        for idx in df.index[test & (y != all_pred)]:
            errors.append(dict(task=task, sample_id=df.at[idx, 'sample_id'],
                load_hp=df.at[idx, 'load_hp'], actual=y[idx], predicted=all_pred[idx]))
        log(f'{task}: {bestname}, 验证 Macro-F1={score:.4f}')

    # 看板严重程度按二分类门控；训练/验证/测试三套结果均使用相同规则。
    diag.loc[diag.binary_pred.eq('Normal'), 'severity_pred'] = None
    diag['prediction_scope'] = diag.split.map({
        'train': '训练内预测（非独立评价）',
        'validation': '验证集预测（用于模型选择）',
        'test': '独立测试集预测（用于最终评价）'
    })
    return diag, metrics, comparisons, errors, importance
