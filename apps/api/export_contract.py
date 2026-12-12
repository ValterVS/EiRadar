import json

from eiradar.main import app

print(json.dumps(app.openapi(), ensure_ascii=False, indent=2))
