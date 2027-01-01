import json
import subprocess
import sys
from pathlib import Path

vectors = json.loads(Path(sys.argv[2]).read_text('utf8'))
for case in vectors['cases']:
    actual = subprocess.check_output([str(Path(sys.argv[1]).resolve()), vectors['durationUs'],
                                     case['from'], case['to'], *vectors['marksUs']], text=True).split()
    if actual != case['hits']:
        sys.exit(f"{case['from']} -> {case['to']} expected {case['hits']}, got {actual}")
