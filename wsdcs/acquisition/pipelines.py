import json
import hashlib
from wsdcs.config import Config

class WSDCSPipeline:
    def __init__(self):
        self.raw_dir = Config.RAW_DIR
        self.raw_dir.mkdir(parents=True, exist_ok=True)

    def process_item(self, item, spider):
        url = item["url"]
        url_hash = hashlib.sha256(url.encode('utf-8')).hexdigest()
        
        # Save as individual json file in raw folder
        file_path = self.raw_dir / f"{url_hash}.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(item, f, ensure_ascii=False, indent=2)
            
        spider.log(f"Saved raw document: {url} -> {file_path.name}")
        return item
