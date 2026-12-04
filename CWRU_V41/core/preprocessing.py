"""仅在训练集拟合特征筛选及标准化参数。"""
import pandas as pd
import joblib
from sklearn.preprocessing import StandardScaler

def preprocess(df, cols, out, save):
    """验证集和测试集仅 transform，不参与拟合。"""
    tr = df.split.eq('train')
    # 相关性与方差均只从训练窗口估计。
    corr = df.loc[tr, cols].corr()
    corr.to_csv(out / 'feature_correlation.csv', encoding='utf-8-sig')
    selected = []
    for c in cols:
        if df.loc[tr, c].std() > 1e-12 and (not any((abs(corr.loc[c, k]) > 0.95 for k in selected))):
            selected.append(c)
    # 验证和测试窗口只使用训练集拟合的参数。
    scaler = StandardScaler().fit(df.loc[tr, selected])
    X = scaler.transform(df[selected])
    joblib.dump((selected, scaler), out / 'preprocessor.joblib')
    save(pd.concat([df[['sample_id', 'split']], pd.DataFrame(X, columns=selected)], axis=1), 'standardized_features.csv')
    save(df, 'operation_features.csv')
    return (X, selected)
