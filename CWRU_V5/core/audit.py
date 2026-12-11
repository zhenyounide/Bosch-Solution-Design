"""可追溯的分组与窗口完整性审计。"""
import json

def audit_split(meta, df, out, save):
    """检查集合交叉、窗口重复及元数据继承；失败即中止。"""
    names = ['train', 'validation', 'test']
    groups = {name: set(df.loc[df.split.eq(name), 'source_file']) for name in names}
    overlaps = {f'{a}/{b}': sorted(groups[a] & groups[b]) for i, a in enumerate(names) for b in names[i + 1:]}
    expected = df.source_file.map(meta.set_index('source_file').split)
    report = {'overlaps': overlaps, 'duplicate_sample_ids': int(df.sample_id.duplicated().sum()), 'split_mismatches': int(expected.ne(df.split).sum()), 'records': {k: len(v) for k, v in groups.items()}, 'windows': {k: int(df.split.eq(k).sum()) for k in names}, 'scope': '原始记录级；不证明跨物理轴承独立性'}
    report['passed'] = not any(overlaps.values()) and (not report['duplicate_sample_ids']) and (not report['split_mismatches']) and all(groups.values()) and (set(df.split) == set(names))
    (out / 'leakage_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    save(df.groupby(['split', 'state', 'load_hp']).agg(records=('source_file', 'nunique'), windows=('sample_id', 'size')).reset_index(), 'split_statistics.csv')
    if not report['passed']:
        raise ValueError('分组审计失败，请查看 leakage_audit.json')
