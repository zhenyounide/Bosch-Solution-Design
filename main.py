# -*- coding: utf-8 -*-
"""CWRU 离线诊断：选择目录，按原始记录分组，输出 Power BI 数据。"""
import re, sys, traceback, threading, queue
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def run(root, out, log):
    import numpy as np
    import pandas as pd
    from scipy.io import loadmat
    from scipy.signal import resample_poly, hilbert
    from scipy.stats import kurtosis, skew
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.svm import SVC
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, precision_recall_fscore_support
    import joblib
    out.mkdir(parents=True, exist_ok=True)
    def save(df, name): df.to_csv(out/name, index=False, encoding='utf-8-sig')
    records=[]; audit=[]; windows=[]
    for p in sorted(root.rglob('*.mat')):
        if '__MACOSX' in p.parts or p.name.startswith('._'): continue
        try:
            hp=next(int(m.group(1)) for part in p.parts if (m:=re.fullmatch(r'([0-3])HP',part,re.I)))
            m=re.search(r'(IR|OR|B)(007|014|021)',p.stem,re.I)
            normal='normal' in p.stem.lower()
            if not normal and not m: raise ValueError('未知标签')
            fault='Normal' if normal else {'IR':'Inner_Race','OR':'Outer_Race','B':'Ball'}[m[1].upper()]
            sev=None if normal else {'007':'Mild','014':'Moderate','021':'Severe'}[m[2]]
            # 正常基线采样率需按数据来源核实；界面提供设置。
            fs=normal_fs if normal else 12000
            if not normal and not re.search(r'12k.*drive.end',p.stem,re.I): raise ValueError('非选定12k驱动端子集')
            mat=loadmat(p); keys=[k for k in mat if k.lower().endswith('de_time')]
            record_id=re.search(r'_(\d+)$',p.stem)
            if record_id:
                expected=f'X{int(record_id.group(1)):03d}_DE_time'
                matched=[k for k in keys if k.lower()==expected.lower()]
                if len(matched)==1: keys=matched
                elif len(keys)!=1: raise ValueError('无法匹配文件编号对应DE通道')
            if len(keys)!=1: raise ValueError('DE通道缺失或不唯一')
            x=np.asarray(mat[keys[0]],float).ravel(); rpm=next((float(np.asarray(v).ravel()[0]) for k,v in mat.items() if k.lower().endswith('rpm')),np.nan)
            if not np.isfinite(x).all(): raise ValueError('信号存在非有限值')
            if fs==48000: x=resample_poly(x,1,4)
            if len(x)<2048: raise ValueError('信号过短')
            fid=p.relative_to(root).as_posix(); state=fault+'_'+str(sev)
            records.append(dict(source_file=fid,load_hp=hp,fault_true=fault,severity_true=sev,rpm=rpm,original_fs=fs,sampling_rate_hz=12000,state=state))
            windows.append(x); audit.append(dict(source_file=fid,status='OK',reason='',signal_key=keys[0]))
        except Exception as e: audit.append(dict(source_file=str(p),status='SKIP',reason=str(e)))
    save(pd.DataFrame(audit),'file_audit.csv')
    if not records: raise ValueError('没有有效数据，请检查目录及 file_audit.csv')
    meta=pd.DataFrame(records); meta['split']=''
    # 每种实验状态至少三个独立文件；四个文件时采用2/1/1，保证每类覆盖。
    rng=np.random.default_rng(42)
    # 在保持每个实验状态独立分组的前提下，尽量平衡各负载。
    groups=list(meta.groupby('state'))
    best_cost=float('inf'); best_split=None
    for attempt in range(500):
        assignment={}; counts=np.zeros((3,4),int)
        for state,g in groups:
            ids=rng.permutation(g.index); n=len(ids)
            if n<3: raise ValueError(f'{state} 独立记录不足3条，无法安全三分')
            nt=max(1,round(n*.15)); nv=max(1,round(n*.15))
            for k,subset in enumerate([ids[nt+nv:],ids[nt:nt+nv],ids[:nt]]):
                for idx in subset:
                    assignment[idx]=['train','validation','test'][k]
                    counts[k,int(meta.at[idx,'load_hp'])]+=1
        cost=((counts-counts.mean(axis=1,keepdims=True))**2).sum()
        if cost<best_cost: best_cost=cost; best_split=assignment
    meta['split']=meta.index.map(best_split)
    if set(meta.fault_true)!= {'Normal','Inner_Race','Outer_Race','Ball'} or set(meta.severity_true.dropna())!={'Mild','Moderate','Severe'}: raise ValueError('故障类别或等级不完整')
    save(meta,'equipment_info.csv'); log(f'有效原始记录 {len(meta)}；开始特征提取')
    rows=[]
    for i,x in enumerate(windows):
        rec=meta.iloc[i].to_dict()
        for start in range(0,len(x)-2047,2048):
            raw=x[start:start+2048]; z=raw-raw.mean(); a=np.abs(z); eps=1e-12
            rms=np.sqrt(np.mean(z*z)); power=np.abs(np.fft.rfft(z*np.hanning(len(z))))**2; f=np.fft.rfftfreq(len(z),1/12000); total=power.sum()+eps
            env=np.abs(hilbert(z)); ep=np.abs(np.fft.rfft(env-env.mean()))**2
            feat=dict(mean=raw.mean(),variance=z.var(),std=z.std(),rms=rms,peak=a.max(),peak_to_peak=np.ptp(z),kurtosis=kurtosis(z,fisher=False) if rms>eps else 0,skewness=skew(z) if rms>eps else 0,crest_factor=a.max()/(rms+eps),clearance_factor=a.max()/(np.mean(np.sqrt(a))**2+eps),dominant_freq=f[np.argmax(power)],spectral_energy=total/len(z)**2,centroid=(f*power).sum()/total,envelope_peak=f[1+np.argmax(ep[1:])])
            for j,(lo,hi) in enumerate([(0,500),(500,1500),(1500,3000),(3000,6001)]): feat[f'band_{j}']=power[(f>=lo)&(f<hi)].sum()/total
            rows.append(dict(**rec,**feat,sample_id=f'{rec["source_file"]}:{start}',start_index=start,window_length=2048,channel='DE',replay_seconds=start/12000))
    df=pd.DataFrame(rows); cols=list(feat); tr=df.split.eq('train'); va=df.split.eq('validation'); te=df.split.eq('test')
    corr=df.loc[tr,cols].corr(); corr.to_csv(out/'feature_correlation.csv',encoding='utf-8-sig'); selected=[]
    for c in cols:
        if df.loc[tr,c].std()>1e-12 and not any(abs(corr.loc[c,k])>.95 for k in selected): selected.append(c)
    scaler=StandardScaler().fit(df.loc[tr,selected]); X=scaler.transform(df[selected]); joblib.dump((selected,scaler),out/'preprocessor.joblib')
    save(pd.concat([df[['sample_id','split']],pd.DataFrame(X,columns=selected)],axis=1),'standardized_features.csv'); save(df,'operation_features.csv')
    diag=df[['sample_id','source_file','load_hp','split','fault_true','severity_true']].copy(); metrics=[]; comparisons=[]; errors=[]; importance=[]
    for task,y in [('binary',df.fault_true.map(lambda x:'Normal' if x=='Normal' else 'Abnormal')),('fault',df.fault_true),('severity',df.severity_true)]:
        valid=y.notna(); train=tr&valid; val=va&valid; test=te&valid; best=None; score=-1
        candidates=[(f'RF_depth_{d}',RandomForestClassifier(n_estimators=200,max_depth=d,class_weight='balanced_subsample',random_state=42,n_jobs=1)) for d in [None,12]]+[(f'SVM_C_{c}',SVC(C=c,class_weight='balanced')) for c in [1,10]]
        for name,model in candidates:
            model.fit(X[train],y[train]); pred=model.predict(X[val]); f1=precision_recall_fscore_support(y[val],pred,average='macro',zero_division=0)[2]; comparisons.append(dict(task=task,model=name,validation_macro_f1=f1))
            if f1>score: best,score,bestname=model,f1,name
            if hasattr(model,'feature_importances_'): importance.extend(dict(task=task,model=name,feature=c,importance=v) for c,v in zip(selected,model.feature_importances_))
        joblib.dump(best,out/f'{task}.joblib'); pred=best.predict(X); diag[task+'_pred']=pred
        if task=='severity': diag.loc[diag.binary_pred.eq('Normal'),task+'_pred']=None
        for hp in ['all',0,1,2,3]:
            mask=test if hp=='all' else test&df.load_hp.eq(hp)
            if not mask.any(): continue
            p,r,f,_=precision_recall_fscore_support(y[mask],pred[mask],average='macro',zero_division=0)
            metrics.append(dict(task=task,model=bestname,load_hp=hp,accuracy=accuracy_score(y[mask],pred[mask]),precision_macro=p,recall_macro=r,macro_f1=f,n=int(mask.sum())))
        labels=sorted(y[valid].unique()); pd.DataFrame(confusion_matrix(y[test],pred[test],labels=labels),index=labels,columns=labels).to_csv(out/f'{task}_confusion_matrix.csv',encoding='utf-8-sig')
        pd.DataFrame(classification_report(y[test],pred[test],output_dict=True,zero_division=0)).T.to_csv(out/f'{task}_classification_report.csv',encoding='utf-8-sig')
        for idx in df.index[test & (y!=pred)]: errors.append(dict(task=task,sample_id=df.at[idx,'sample_id'],load_hp=df.at[idx,'load_hp'],actual=y[idx],predicted=pred[idx]))
        log(f'{task}: {bestname}, 验证 Macro-F1={score:.4f}')
    save(diag,'diagnosis_results.csv'); save(pd.DataFrame(metrics),'model_metrics.csv'); save(pd.DataFrame(comparisons),'algorithm_comparison.csv'); save(pd.DataFrame(importance),'feature_importance.csv'); save(pd.DataFrame(errors,columns=['task','sample_id','load_hp','actual','predicted']),'error_analysis.csv')
    alerts=diag[diag.binary_pred.eq('Abnormal')][['sample_id','source_file']].copy(); alerts['status']='模拟待确认'; alerts['action']='检查轴承振动'; save(alerts,'maintenance_events.csv')
    (out/'validation_report.md').write_text('# 模型效果验证与分析\n\n'+pd.DataFrame(metrics).to_string(index=False)+'\n\n误判窗口见 error_analysis.csv。按原始记录划分，实际比例见 equipment_info.csv。严重程度指标在真实故障上独立计算。不同负载可能来自同一物理轴承，不能证明跨轴承泛化。离线回放不是实时监测或寿命预测。',encoding='utf-8')
    # ==============================
    # Power BI 数据自动导出
    # ==============================

    powerbi_out = Path(__file__).resolve().parent / 'powerBI'
    powerbi_out.mkdir(parents=True, exist_ok=True)
    
    # 合并信号特征与模型诊断结果
    monitoring = df.merge(
        diag[['sample_id', 'binary_pred',
          'fault_pred', 'severity_pred']],
        on='sample_id',
        how='left',
        validate='one_to_one'
        )

    # 中文故障类型映射
    fault_map = {
        'Normal': '正常',
        'Inner_Race': '内圈',
        'Outer_Race': '外圈',
        'Ball': '滚动体'
        }
    
    # 中文故障等级映射
    severity_map = {
        'Mild': '轻度',
        'Moderate': '中度',
        'Severe': '重度'
        }

    # 诊断状态
    monitoring['诊断状态'] = monitoring['binary_pred'].map({
        'Normal': '正常',
        'Abnormal': '异常'
        })

    # 预测故障与真实故障
    monitoring['预测故障'] = monitoring['fault_pred'].map(fault_map)
    monitoring['真实故障'] = monitoring['fault_true'].map(fault_map)

    # 预测等级与真实等级
    monitoring['预测等级'] = monitoring['severity_pred'].map(severity_map)
    monitoring.loc[
        monitoring['binary_pred'].eq('Normal'),
        '预测等级'
        ] = '正常'

    monitoring['真实等级'] = monitoring['severity_true'].map(severity_map)
    monitoring.loc[
        monitoring['fault_true'].eq('Normal'),
        '真实等级'
        ] = '正常'

    # 工况
    monitoring['工况'] = monitoring['load_hp'].astype(str) + 'HP'

    # 预警等级
    monitoring['预警'] = monitoring['预测等级'].map({
        '正常': '正常',
        '轻度': '黄色预警',
        '中度': '橙色预警',
        '重度': '红色预警'
        })

    # 数据集
    monitoring['数据集'] = monitoring['split'].map({
        'train': '训练集',
        'validation': '验证集',
        'test': '测试集'
        })

    # 故障分类是否正确
    monitoring['故障分类正确'] = (
        monitoring['fault_pred'] == monitoring['fault_true']
        ).astype(int)

    # 导出 Power BI 所需的四张数据表
    monitoring.to_csv(
        powerbi_out / 'monitoring.csv',
        index=False,
        encoding='utf-8-sig'
        )

    meta.to_csv(
        powerbi_out / 'equipment_info.csv',
        index=False,
        encoding='utf-8-sig'
        )

    pd.DataFrame(metrics).to_csv(
        powerbi_out / 'model_metrics.csv',
        index=False,
        encoding='utf-8-sig'
        )

    pd.DataFrame(comparisons).to_csv(
        powerbi_out / 'algorithm_comparison.csv',
        index=False,
        encoding='utf-8-sig'
        )

    log(f'Power BI 数据导出完成，共 {len(monitoring)} 个诊断窗口')
    log(f'Power BI 数据目录：{powerbi_out}')
    
    
    log('完成：'+str(out))


def gui():
    global normal_fs
    app=tk.Tk(); app.title('CWRU 预测性维护 V3.1'); app.geometry('780x480')
    path=tk.StringVar(); fs=tk.StringVar(value='48000'); q=queue.Queue()
    ttk.Label(app,text='选择正式 cwru_data 文件夹').pack(pady=8)
    ttk.Entry(app,textvariable=path,width=90).pack(); ttk.Button(app,text='浏览文件夹',command=lambda:path.set(filedialog.askdirectory())).pack(pady=5)
    ttk.Label(app,text='正常基线原始采样率（请按数据说明核实）').pack(); ttk.Combobox(app,textvariable=fs,values=['12000','48000'],state='readonly').pack()
    text=tk.Text(app,height=15); text.pack(fill='both',expand=True,padx=10,pady=10)
    def start():
        global normal_fs
        if not path.get(): messagebox.showerror('提示','请选择目录'); return
        text.delete('1.0','end'); normal_fs=int(fs.get()); root=Path(path.get()); out=Path(__file__).resolve().parent/'results_v31'; button.config(state='disabled')
        def work():
            try: run(root,out,q.put)
            except Exception: q.put(traceback.format_exc())
            finally: q.put(None)
        threading.Thread(target=work,daemon=True).start()
    def poll():
        while not q.empty():
            s=q.get(); button.config(state='normal') if s is None else text.insert('end',s+'\n'); text.see('end')
        app.after(150,poll)
    button=ttk.Button(app,text='一键运行全部流程',command=start); button.pack(pady=5); poll(); app.mainloop()

if __name__=='__main__': gui()
