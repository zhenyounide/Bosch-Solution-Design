"""非重叠窗口及振动时域、频域、包络特征。"""
import numpy as np
import pandas as pd
from scipy.signal import hilbert
from scipy.stats import kurtosis, skew

def extract_features(meta, windows):
    """窗口继承原始文件的 split；返回特征表和特征列名。"""
    rows = []
    # 每条记录先确定 split，再切分窗口，禁止窗口随机划分。
    for i, x in enumerate(windows):
        rec = meta.iloc[i].to_dict()
        for start in range(0, len(x) - 2047, 2048):
            raw = x[start:start + 2048]
            z = raw - raw.mean()
            a = np.abs(z)
            eps = 1e-12
            rms = np.sqrt(np.mean(z * z))
            power = np.abs(np.fft.rfft(z * np.hanning(len(z)))) ** 2
            f = np.fft.rfftfreq(len(z), 1 / 12000)
            total = power.sum() + eps
            env = np.abs(hilbert(z))
            ep = np.abs(np.fft.rfft(env - env.mean())) ** 2
            feat = dict(mean=raw.mean(), variance=z.var(), std=z.std(), rms=rms, peak=a.max(), peak_to_peak=np.ptp(z), kurtosis=kurtosis(z, fisher=False) if rms > eps else 0, skewness=skew(z) if rms > eps else 0, crest_factor=a.max() / (rms + eps), clearance_factor=a.max() / (np.mean(np.sqrt(a)) ** 2 + eps), dominant_freq=f[np.argmax(power)], spectral_energy=total / len(z) ** 2, centroid=(f * power).sum() / total, envelope_peak=f[1 + np.argmax(ep[1:])])
            for j, (lo, hi) in enumerate([(0, 500), (500, 1500), (1500, 3000), (3000, 6001)]):
                feat[f'band_{j}'] = power[(f >= lo) & (f < hi)].sum() / total
            rows.append(dict(**rec, **feat, sample_id=f"{rec['source_file']}:{start}", start_index=start, window_length=2048, channel='DE', replay_seconds=start / 12000))
    return (pd.DataFrame(rows), list(feat))
