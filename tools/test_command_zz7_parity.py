import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import test_command_other_dimension_parity as t
if __name__ == '__main__':
    raise SystemExit(t.main())
