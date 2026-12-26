"""Package the checked local inputs for a single browser button."""
import json,base64
from pathlib import Path
root=Path(__file__).resolve().parent
names=['run.py','checks.json','paper.json','layout.zip']+['inputs/'+n+'.csv' for n in ('adjudication','codebook','conditions','decisions','episodes','lineage','recipient_groups','relations','reviewed','reviews')]
data={k:base64.b64encode((root/k).read_bytes()).decode('ascii') for k in names}
(root/'index.html').write_text((root/'page.template').read_text().replace('BUNDLE_HERE',json.dumps(data,separators=(',',':'))))
