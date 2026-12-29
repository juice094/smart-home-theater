import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from web import app

print("static_folder:", app.app.static_folder)
print("exists:", os.path.exists(app.app.static_folder))
css_path = os.path.join(app.app.static_folder, "css", "style.css")
print("css exists:", os.path.exists(css_path))
print("url_map static:")
for rule in app.app.url_map.iter_rules():
    if "static" in rule.endpoint:
        print(rule)
