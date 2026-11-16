import os
import re

base = r"D:\HealOps"
for fe in ["frontend_sre_dashboard", "frontend_shopstream"]:
    p = os.path.join(base, fe, "src")
    for root, dirs, files in os.walk(p):
        for f in files:
            if f.endswith((".js", ".jsx", ".ts", ".tsx")):
                fp = os.path.join(root, f)
                with open(fp, "r", encoding="utf-8") as s:
                    txt = s.read()
                    urls = re.findall(r"http[s]?://[^\s'\"`]+", txt)
                    if urls:
                        print(f"{fe}/{f}: {set(urls)}")

