import os, sys, threading, queue, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from diagnosis_core import run
BASE = Path(sys.executable if getattr(sys, 'frozen', False) else Path(__file__).parent.parent / 'main.py').resolve().parent

def gui():
    app = tk.Tk()
    app.title('CWRU 设备预测性维护监控平台 V4.1')
    app.geometry('920x650')
    app.minsize(760, 550)
    app.configure(bg='#edf2f7')
    q = queue.Queue()
    busy = False
    path = tk.StringVar()
    fs = tk.StringVar(value='48000')
    target = tk.StringVar(value=str(BASE / 'powerBI'))
    # 默认从本版本自己的 powerBI 文件夹查找报表，不依赖旧版本目录。
    default_reports = sorted((BASE / 'powerBI').glob('*.pbix')) if (BASE / 'powerBI').exists() else []
    report = tk.StringVar(value=str(default_reports[0]) if default_reports else '')
    status = tk.StringVar(value='系统就绪')
    header = tk.Frame(app, bg='#123249')
    header.pack(fill='x')
    tk.Label(header, text='CWRU 设备预测性维护监控平台', font=('Microsoft YaHei UI', 21, 'bold'), fg='white', bg='#123249').pack(anchor='w', padx=24, pady=(18, 4))
    tk.Label(header, text='V4.1  |  独立测试集离线回放 · Power BI 数据接口', fg='#dce8f2', bg='#123249').pack(anchor='w', padx=24, pady=(0, 18))
    body = ttk.Frame(app, padding=20)
    body.pack(fill='both', expand=True)
    body.columnconfigure(1, weight=1)

    def field(row, label, var, choose):
        ttk.Label(body, text=label).grid(row=row, column=0, sticky='w', pady=7)
        ttk.Entry(body, textvariable=var).grid(row=row, column=1, sticky='ew', padx=8)
        ttk.Button(body, text='浏览', command=choose).grid(row=row, column=2)

    def folder(var):
        v = filedialog.askdirectory()
        if v:
            var.set(v)

    def pbix():
        v = filedialog.askopenfilename(filetypes=[('Power BI', '*.pbix')])
        if v:
            report.set(v)
    field(0, '原始数据目录', path, lambda: folder(path))
    field(1, 'Power BI CSV目录', target, lambda: folder(target))
    field(2, 'Power BI 报表', report, pbix)
    ttk.Label(body, text='正常基线采样率（核实后选择）').grid(row=3, column=0, sticky='w')
    ttk.Combobox(body, textvariable=fs, values=['12000', '48000'], state='readonly').grid(row=3, column=1, sticky='w', padx=8)
    log = tk.Text(body, height=15, bg='white', fg='#123249', wrap='word')
    log.grid(row=6, column=0, columnspan=3, sticky='nsew', pady=12)
    body.rowconfigure(6, weight=1)
    progress = ttk.Progressbar(body, mode='indeterminate')
    progress.grid(row=5, column=0, columnspan=3, sticky='ew', pady=8)

    def start():
        nonlocal busy
        if busy:
            return
        if not path.get() or not Path(path.get()).is_dir() or (not target.get()):
            messagebox.showerror('提示', '请选择有效数据目录和导出目录')
            return
        root = Path(path.get())
        dest = Path(target.get())
        rate = int(fs.get())
        busy = True
        button.config(state='disabled')
        progress.start()
        status.set('正在运行')
        log.delete('1.0', 'end')

        def work():
            try:
                run(root, BASE / 'results_v41', lambda s: q.put(('log', s)), rate, dest)
                q.put(('done', '运行完成，请在 Power BI 中点击刷新'))
            except Exception:
                q.put(('error', traceback.format_exc()))
        threading.Thread(target=work, daemon=True).start()

    def open_report():
        if not report.get() or not Path(report.get()).is_file():
            pbix()
        if report.get():
            try:
                os.startfile(report.get())
            except Exception as e:
                messagebox.showerror('无法打开报表', str(e))
    actions = ttk.Frame(body)
    actions.grid(row=4, column=0, columnspan=3, sticky='w', pady=12)
    button = ttk.Button(actions, text='一键运行全部流程', command=start)
    button.pack(side='left', padx=4)
    ttk.Button(actions, text='打开 Power BI 报表', command=open_report).pack(side='left', padx=4)
    ttk.Label(body, textvariable=status).grid(row=7, column=0, columnspan=3, sticky='w')

    def poll():
        nonlocal busy
        while not q.empty():
            kind, s = q.get()
            log.insert('end', s + '\n')
            log.see('end')
            if kind != 'log':
                busy = False
                progress.stop()
                button.config(state='normal')
                status.set('运行失败' if kind == 'error' else s)
        app.after(150, poll)

    def close():
        if not busy or messagebox.askyesno('确认', '任务仍在运行，退出可能中断文件写入。继续？'):
            app.destroy()
    app.protocol('WM_DELETE_WINDOW', close)
    poll()
    app.mainloop()
