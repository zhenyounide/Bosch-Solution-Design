"""按原始记录分层划分，不允许窗口随机跨集合。"""
import numpy as np

def split_records(meta):
    """按故障类型和等级分层，固定种子并尽量平衡负载。"""
    meta = meta.copy()
    meta['split'] = ''
    rng = np.random.default_rng(42)
    groups = list(meta.groupby('state'))
    best_cost = float('inf')
    best_split = None
    for attempt in range(500):
        assignment = {}
        counts = np.zeros((3, 4), int)
        for state, g in groups:
            ids = rng.permutation(g.index)
            n = len(ids)
            if n < 3:
                raise ValueError(f'{state} 独立记录不足3条，无法安全三分')
            nt = max(1, round(n * 0.15))
            nv = max(1, round(n * 0.15))
            for k, subset in enumerate([ids[nt + nv:], ids[nt:nt + nv], ids[:nt]]):
                for idx in subset:
                    assignment[idx] = ['train', 'validation', 'test'][k]
                    counts[k, int(meta.at[idx, 'load_hp'])] += 1
        cost = ((counts - counts.mean(axis=1, keepdims=True)) ** 2).sum()
        if cost < best_cost:
            best_cost = cost
            best_split = assignment
    meta['split'] = meta.index.map(best_split)
    if set(meta.fault_true) != {'Normal', 'Inner_Race', 'Outer_Race', 'Ball'} or set(meta.severity_true.dropna()) != {'Mild', 'Moderate', 'Severe'}:
        raise ValueError('故障类别或等级不完整')
    return meta
