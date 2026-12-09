"""Wayback Machine から Stella/Satellite の保存版を列挙し、docs/ に登録用ファイルを生成する。"""
import json, os, time, urllib.request, urllib.error

TABLES = {"st": "Stella", "sl": "Satellite"}
BASE = "https://stellabms.xyz/{t}/"
WB = "https://web.archive.org/web/{ts}id_/{url}"
OUT = "docs"
UA = {"User-Agent": "wayback-stella-builder/1.0"}

def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))

def snapshots(t):
    url = ("https://web.archive.org/cdx/search/cdx?url=" + BASE.format(t=t)[8:] + "score.json"
           "&output=json&fl=timestamp&filter=statuscode:200&collapse=digest")
    rows = json.loads(get(url) or b"[]")
    return [r[0] for r in rows[1:]]

def fmt(ts):
    return f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"

def build_one(t, ts):
    d = os.path.join(OUT, t, ts)
    if os.path.exists(os.path.join(d, "score.json")):
        return True
    src = BASE.format(t=t)
    try:
        header = json.loads(get(WB.format(ts=ts, url=src + "header.json")))
    except Exception as e:
        print("header fallback", t, ts, e)
        header = {"name": TABLES[t], "symbol": t}
    header["name"] = f"{header.get('name', TABLES[t])} ({fmt(ts)})"
    # 譜面データもこのサイトに置く（beatoraja が web.archive.org に直接アクセスしないようにする）
    data = get(WB.format(ts=ts, url=src + "score.json"))
    json.loads(data)  # 壊れたデータは置かない
    header["data_url"] = "score.json"
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "score.json"), "wb") as f:
        f.write(data)
    with open(os.path.join(d, "header.json"), "w", encoding="utf-8") as f:
        json.dump(header, f, ensure_ascii=False)
    with open(os.path.join(d, "table.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html><head><meta charset="utf-8">'
                '<meta name="bmstable" content="header.json">'
                f'<title>{header["name"]}</title></head><body>{header["name"]}</body></html>')
    time.sleep(1.5)
    return True

def main():
    index = {}
    for t in TABLES:
        ts_list = snapshots(t)
        print(t, len(ts_list), "snapshots")
        for ts in ts_list:
            build_one(t, ts)
        index[t] = sorted(ts_list, reverse=True)
    with open(os.path.join(OUT, "snapshots.json"), "w") as f:
        json.dump(index, f)

if __name__ == "__main__":
    main()
