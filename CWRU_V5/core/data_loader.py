"""读取指定 CWRU 12k 驱动端子集；核查通道、标签及重复信号。"""
import re
import hashlib
import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.signal import resample_poly

def load_records(root, normal_fs, save):
    """返回原始记录元数据与一一对应的信号；异常文件写入审计表。"""
    records, audit, windows = ([], [], [])
    raw_hashes, processed_hashes, duplicates = (set(), set(), [])
    for p in sorted(root.rglob('*.mat')):
        if '__MACOSX' in p.parts or p.name.startswith('._'):
            continue
        try:
            hp = next((int(m.group(1)) for part in p.parts if (m := re.fullmatch('([0-3])HP', part, re.I))))
            m = re.search('(IR|OR|B)(007|014|021)', p.stem, re.I)
            normal = 'normal' in p.stem.lower()
            if not normal and (not m):
                raise ValueError('未知标签')
            fault = 'Normal' if normal else {'IR': 'Inner_Race', 'OR': 'Outer_Race', 'B': 'Ball'}[m[1].upper()]
            sev = None if normal else {'007': 'Mild', '014': 'Moderate', '021': 'Severe'}[m[2]]
            fs = normal_fs if normal else 12000
            if not normal and (not re.search('12k.*drive.end', p.stem, re.I)):
                raise ValueError('非选定12k驱动端子集')
            mat = loadmat(p)
            keys = [k for k in mat if k.lower().endswith('de_time')]
            record_id = re.search('_(\\d+)$', p.stem)
            if record_id:
                expected = f'X{int(record_id.group(1)):03d}_DE_time'
                matched = [k for k in keys if k.lower() == expected.lower()]
                if len(matched) == 1:
                    keys = matched
                elif len(keys) != 1:
                    raise ValueError('无法匹配文件编号对应DE通道')
            if len(keys) != 1:
                raise ValueError('DE通道缺失或不唯一')
            x = np.asarray(mat[keys[0]], float).ravel()
            rpm = next((float(np.asarray(v).ravel()[0]) for k, v in mat.items() if k.lower().endswith('rpm')), np.nan)
            if not np.isfinite(x).all():
                raise ValueError('信号存在非有限值')
            digest = hashlib.sha256(np.asarray(x, dtype='<f8').tobytes()).hexdigest()
            if fs == 48000:
                x = resample_poly(x, 1, 4)
            processed_digest = hashlib.sha256(np.asarray(x, dtype='<f8').tobytes()).hexdigest()
            if digest in raw_hashes or processed_digest in processed_hashes:
                duplicates.append(str(p))
                raise ValueError('重复信号内容')
            raw_hashes.add(digest)
            processed_hashes.add(processed_digest)
            if len(x) < 2048:
                raise ValueError('信号过短')
            fid = p.relative_to(root).as_posix()
            state = fault + '_' + str(sev)
            records.append(dict(source_file=fid, load_hp=hp, fault_true=fault, severity_true=sev, rpm=rpm, original_fs=fs, sampling_rate_hz=12000, state=state))
            windows.append(x)
            audit.append(dict(source_file=fid, status='OK', reason='', signal_key=keys[0]))
        except Exception as e:
            audit.append(dict(source_file=str(p), status='SKIP', reason=str(e)))
    save(pd.DataFrame(audit), 'file_audit.csv')
    if duplicates:
        raise ValueError('发现重复信号，停止训练；请检查 file_audit.csv')
    if not records:
        raise ValueError('没有有效数据，请检查目录及 file_audit.csv')
    return (pd.DataFrame(records), windows)
