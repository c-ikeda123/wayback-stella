"""Stella 更新履歴（data/stella_history.json）から、更新日ごとの Stella/Satellite 表を docs/h/ に作る。

- 表に入っている譜面とレベルは、更新履歴の承認済み項目（正式追加・正式削除・レベル変更・表の移動）から作る。
- 更新履歴に出てこない譜面や、他の表へ移った譜面のレベルは、Wayback Machine の保存版（data/wayback/）で補う。
"""
import json, os, bisect, collections

HIST = "data/stella_history.json"
EXTRA = "data/stella_extra.json"  # {"songs": {songId: {md5, sha256, title, artist}}, "scores": {st: [...], ...}, "fetched": ISO}
OUT = "docs/h"
F = ["time", "tid", "sid", "md5", "type", "table", "to", "orig", "chg", "title", "stable", "slevel", "status"]
TABLES = {"ST": ("st", "Stella"), "SL": ("sl", "Satellite")}
KEEP = ("md5", "sha256", "title", "artist")


def load_rows():
    rows = [dict(zip(F, r)) for r in json.load(open(HIST, encoding="utf-8"))]
    return sorted([r for r in rows if r["status"] == "accept"], key=lambda r: (r["time"], r["tid"]))


def load_extra():
    if not os.path.exists(EXTRA):
        return {"songs": {}, "scores": {}, "fetched": None}
    return json.load(open(EXTRA, encoding="utf-8"))


def load_snaps(t, extra):
    """保存版（と取得時点の現行表）を古い順に [(iso, {md5: entry})] で返す。"""
    idx = json.load(open("data/wayback/snapshots.json"))
    out = []
    for ts in sorted(idx.get(t, [])):
        p = f"data/wayback/{t}/{ts}/score.json"
        if os.path.exists(p):
            iso = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}T{ts[8:10]}:{ts[10:12]}:{ts[12:14]}Z"
            out.append((iso, {e["md5"]: e for e in json.load(open(p, encoding="utf-8")) if e.get("md5")}))
    if extra["scores"].get(t) and extra["fetched"]:
        out.append((extra["fetched"], {e["md5"]: e for e in extra["scores"][t] if e.get("md5")}))
    return out


def nearest(snaps, at, key):
    """md5 を含む保存版のうち、at に最も近いものの項目を返す。"""
    best = None
    for iso, m in snaps:
        if key in m:
            d = abs((int(iso[:4]) * 400 + int(iso[5:7]) * 32 + int(iso[8:10])) -
                    (int(at[:4]) * 400 + int(at[5:7]) * 32 + int(at[8:10])))
            if best is None or d < best[0]:
                best = (d, m[key])
    return best[1] if best else None


def main():
    rows = load_rows()
    extra = load_extra()
    md5 = {r["sid"]: r["md5"] for r in rows if r["md5"]}
    for sid, e in extra["songs"].items():
        if e.get("md5"):
            md5.setdefault(int(sid), e["md5"])
    hist_md5 = set(md5.values())
    index = {}
    for T, (t, name) in TABLES.items():
        snaps = load_snaps(t, extra)
        mem, lv, last = collections.defaultdict(list), collections.defaultdict(list), {}
        dates = set()
        for r in rows:
            s, ty = r["sid"], r["type"]
            last[s] = r
            hit = True
            if ty == "up_verify" and r["table"] == T: mem[s].append((r["time"], True))
            elif ty == "down_verify" and r["table"] == T: mem[s].append((r["time"], False))
            elif ty == "change_table" and T in (r["table"], r["to"]):
                mem[s].append((r["time"], r["to"] == T))
            elif ty == "change_level" and r["table"] == T: lv[s].append((r["time"], r["orig"], r["chg"]))
            else: hit = False
            if hit: dates.add(r["time"][:10])
        touched = set(mem)  # 履歴に表 T の出入りがある譜面
        prev = None
        index[t] = []
        for day in sorted(dates):
            at = day + "T23:59:59Z"
            cur = {}  # md5 -> (level, title)
            for s, ev in mem.items():
                inside = False
                for tm, v in ev:
                    if tm <= at: inside = v
                if not inside or s not in md5: continue
                later = [x for x in lv[s] if x[0] > at]
                if later: level = later[0][1]
                elif last[s]["stable"] == T: level = last[s]["slevel"]
                else:
                    e = nearest(snaps, at, md5[s])
                    done = [x for x in lv[s] if x[0] <= at]
                    level = e["level"] if e else (done[-1][2] if done else last[s]["slevel"])
                cur[md5[s]] = (str(level), last[s]["title"])
            # 履歴に出てこない譜面：直前の保存版にあれば入れる
            before = [m for iso, m in snaps if iso <= at]
            if before:
                for k, e in before[-1].items():
                    if k not in hist_md5 and k not in cur:
                        cur[k] = (str(e["level"]), e.get("title", ""))
            # score.json を作る
            data = []
            for k, (level, title) in cur.items():
                e = nearest(snaps, at, k) or {}
                item = {f: e[f] for f in KEEP if e.get(f)}
                item.update(md5=k, title=e.get("title") or title, level=level)
                data.append(item)
            data.sort(key=lambda x: (int(x["level"]) if x["level"].isdigit() else 99, x["title"]))
            d = os.path.join(OUT, t, day.replace("-", ""))
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "score.json"), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            # header.json（コースは日付に最も近い保存版のものを使う）
            hdr = {"name": f"{name} ({day})", "symbol": t, "data_url": "score.json"}
            hs = [(abs(int(iso[:10].replace("-", "")) - int(day.replace("-", ""))), ts)
                  for ts in json.load(open("data/wayback/snapshots.json")).get(t, [])
                  for iso in [f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"]]
            for _, ts in sorted(hs):
                try:
                    h = json.load(open(f"data/wayback/{t}/{ts}/header.json", encoding="utf-8"))
                    if h.get("course"):
                        hdr["course"] = h["course"]; break
                except OSError:
                    pass
            with open(os.path.join(d, "header.json"), "w", encoding="utf-8") as f:
                json.dump(hdr, f, ensure_ascii=False, separators=(",", ":"))
            with open(os.path.join(d, "table.html"), "w", encoding="utf-8") as f:
                f.write('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="bmstable" content="header.json">'
                        f'<title>{hdr["name"]}</title></head><body>{hdr["name"]}</body></html>')
            # 前の更新日との差分
            diff = {"prev": prev[0] if prev else None, "added": [], "removed": [], "changed": []}
            if prev:
                p = prev[1]
                diff["added"] = [{"title": cur[k][1], "level": cur[k][0]} for k in cur if k not in p]
                diff["removed"] = [{"title": p[k][1], "level": p[k][0]} for k in p if k not in cur]
                diff["changed"] = [{"title": cur[k][1], "from": p[k][0], "to": cur[k][0]}
                                   for k in cur if k in p and p[k][0] != cur[k][0]]
            with open(os.path.join(d, "diff.json"), "w", encoding="utf-8") as f:
                json.dump(diff, f, ensure_ascii=False, separators=(",", ":"))
            prev = (day.replace("-", ""), cur)
            index[t].append({"date": day.replace("-", ""), "count": len(cur)})
        print(t, len(index[t]), "dates")
    with open(os.path.join(OUT, "index.json"), "w") as f:
        json.dump(index, f)


if __name__ == "__main__":
    main()
