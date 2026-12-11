# 模型效果验证与分析

    task         model load_hp  accuracy  precision_macro  recall_macro  macro_f1   n
  binary RF_depth_None     all  1.000000         1.000000      1.000000  1.000000 590
  binary RF_depth_None       0  1.000000         1.000000      1.000000  1.000000 118
  binary RF_depth_None       1  1.000000         1.000000      1.000000  1.000000 177
  binary RF_depth_None       2  1.000000         1.000000      1.000000  1.000000 118
  binary RF_depth_None       3  1.000000         1.000000      1.000000  1.000000 177
   fault RF_depth_None     all  1.000000         1.000000      1.000000  1.000000 590
   fault RF_depth_None       0  1.000000         1.000000      1.000000  1.000000 118
   fault RF_depth_None       1  1.000000         1.000000      1.000000  1.000000 177
   fault RF_depth_None       2  1.000000         1.000000      1.000000  1.000000 118
   fault RF_depth_None       3  1.000000         1.000000      1.000000  1.000000 177
severity   RF_depth_12     all  0.900188         0.912125      0.900188  0.898427 531
severity   RF_depth_12       0  0.957627         0.960938      0.957627  0.957551 118
severity   RF_depth_12       1  0.734463         0.844840      0.734463  0.681763 177
severity   RF_depth_12       2  1.000000         1.000000      1.000000  1.000000 118
severity   RF_depth_12       3  0.991525         0.666667      0.661017  0.663818 118

误判窗口见 error_analysis.csv。按原始记录划分，实际比例见 equipment_info.csv。严重程度指标在真实故障测试窗口上独立计算；看板按二分类门控，冲突见 prediction_conflicts.csv。不同负载可能来自同一物理轴承，不能证明跨轴承泛化。离线回放不是实时监测或寿命预测。