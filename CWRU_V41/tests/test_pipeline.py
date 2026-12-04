"""合成信号端到端测试，不代表真实 CWRU 性能。"""
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io import savemat
from core.pipeline import run
from core.audit import audit_split

class PipelineTest(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / 'data'
            rng = np.random.default_rng(42)
            for hp in range(4):
                folder = root / f'{hp}HP'
                folder.mkdir(parents=True)
                for i, label in enumerate(['normal'] + [f'{f}{s}_12k_drive_end' for f in ['IR','OR','B'] for s in ['007','014','021']]):
                    x = rng.normal(size=4096) + np.sin(np.arange(4096)*(i+1)/20)*(i+1)
                    savemat(folder / f'{label}.mat', {'X001_DE_time': x})
            out, bi = base/'results', base/'bi'
            run(root, out, lambda s: None, 12000, bi)
            m = pd.read_csv(bi/'monitoring.csv')
            self.assertEqual(len(m), 80)
            self.assertEqual(set(m.split), {'train', 'validation', 'test'})
            self.assertEqual(m.groupby('split').size().to_dict(), {'test': 20, 'train': 40, 'validation': 20})
            self.assertEqual(len(m.columns), 45)
            self.assertEqual(len(pd.read_csv(bi/'equipment_info.csv')), 40)
            self.assertEqual(len(pd.read_csv(out/'dataset_split.csv')), 40)
            self.assertEqual(len(pd.read_csv(out/'operation_features.csv')), 80)
            self.assertEqual(len(pd.read_csv(out/'test_diagnosis.csv')), 20)
            self.assertEqual(len(pd.read_csv(out/'diagnosis_results.csv')), 80)
            self.assertTrue((m.loc[m.binary_pred.eq('Normal'),'预测等级']=='正常').all())
    def test_overlap_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = pd.DataFrame({'source_file':['a','b'],'split':['train','test']})
            df = pd.DataFrame({'source_file':['a','a','b'],'split':['train','validation','test'],'sample_id':['1','2','3'],'state':['x']*3,'load_hp':[0]*3})
            with self.assertRaises(ValueError):
                audit_split(meta, df, Path(tmp), lambda *args: None)

if __name__ == '__main__':
    unittest.main()
