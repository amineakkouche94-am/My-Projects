import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src' / 'inspection_navigation'))
sys.path.insert(0, str(ROOT / 'tools'))
