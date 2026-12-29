"""Put one family's data into the mockup. build.py DATA.json OUT.html"""
import sys
from pathlib import Path
data,out=sys.argv[1:]
page=(Path(__file__).parent/'page.html').read_text()
Path(out).write_text(page.replace('/*data*/null',Path(data).read_text().strip().replace('</','<\\/'),1))
