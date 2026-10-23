"""One fresh acceptance workspace to preserve all D8 business evidence unchanged."""
import json
from d8_prepare import prepare

if __name__=='__main__':print(json.dumps(prepare(stage='D9')))
