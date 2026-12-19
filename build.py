"""Wayback Machine から Stella/Satellite の保存版を列挙し、docs/ に登録用ファイルを生成する。"""
import json, os, time, concurrent.futures, urllib.request, urllib.error

TABLES = {"st": "Stella", "sl": "Satellite"}
BASE = "https://stellabms.xyz/{t}/"
WB = "https://web.archive.org/web/{ts}id_/{url}"
OUT = "docs"
UA = {"User-Agent": "wayback-stella-builder/1.0"}

def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1:
                raise
            time.sleep(3)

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
    return True

def safe(t, ts):
    try:
        return build_one(t, ts)
    except Exception as e:
        print("error", t, ts, e, flush=True)
        return False

def load(t, ts):
    with open(os.path.join(OUT, t, ts, "score.json"), encoding="utf-8") as f:
        return {e["md5"]: e for e in json.load(f) if e.get("md5")}

def make_diffs(t, stamps):
    """各保存版について、1つ前の保存版との差分（追加・削除・レベル変更）を diff.json に書く。"""
    prev = None
    for ts in sorted(stamps):
        cur = load(t, ts)
        diff = {"prev": None, "added": [], "removed": [], "changed": []}
        if prev:
            pts, p = prev
            diff["prev"] = pts
            row = lambda e: {"title": e.get("title", ""), "level": str(e.get("level", ""))}
            diff["added"] = [row(cur[k]) for k in cur if k not in p]
            diff["removed"] = [row(p[k]) for k in p if k not in cur]
            diff["changed"] = [{"title": cur[k].get("title", ""), "from": str(p[k].get("level", "")),
                                "to": str(cur[k].get("level", ""))}
                               for k in cur if k in p and str(cur[k].get("level")) != str(p[k].get("level"))]
        with open(os.path.join(OUT, t, ts, "diff.json"), "w", encoding="utf-8") as f:
            json.dump(diff, f, ensure_ascii=False)
        prev = (ts, cur)

def main():
    index = {}
    for t in TABLES:
        ts_list = snapshots(t)
        print(t, len(ts_list), "snapshots")
        # 保存版ごとの取得を並列化（Wayback は1件ずつだと遅い）
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            for ts, r in zip(ts_list, ex.map(lambda x: safe(t, x), ts_list)):
                print(t, ts, "ok" if r else "FAILED", flush=True)
        index[t] = sorted([x for x in ts_list if os.path.exists(os.path.join(OUT, t, x, "score.json"))], reverse=True)
    for t, stamps in index.items():
        make_diffs(t, stamps)
    with open(os.path.join(OUT, "snapshots.json"), "w") as f:
        json.dump(index, f)

if __name__ == "__main__":
    main()
