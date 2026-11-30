"""啟動入口（排程與捷徑都呼叫這支）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from backupapp.__main__ import main  # noqa: E402

sys.exit(main())
