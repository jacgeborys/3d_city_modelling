"""Stable entry points for the current Warsaw project."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
OUTPUT = ROOT / 'output'
MASTER = OUTPUT / 'Warsaw_city.blend'
RENDERS = OUTPUT / 'renders'
LOGS = OUTPUT / 'logs'
STATE = ROOT / 'data/work/city/current'
BLENDER = Path(os.environ.get('WARSAW_BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'))
