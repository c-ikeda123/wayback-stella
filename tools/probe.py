import urllib.request, re, sys, time
UA={"User-Agent":"wayback-stella-probe/1.0"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read().decode("utf-8","replace")
h=get("https://stellabms.xyz/history")
open("probe_p1.html","w").write(h)
pages=[int(x) for x in re.findall(r"history\?[^\"']*page=(\d+)",h)]
print("page links:",sorted(set(pages))[-5:])
# 二分探索で最終ページを探す
lo,hi=1,4096
while lo<hi:
    m=(lo+hi+1)//2
    t=get(f"https://stellabms.xyz/history?page={m}")
    has=bool(re.search(r"\d{4}/\d{2}/\d{2}",t))
    print("page",m,has,flush=True); time.sleep(0.5)
    if has: lo=m
    else: hi=m-1
last=get(f"https://stellabms.xyz/history?page={lo}")
open("probe_last.html","w").write(last)
print("LAST PAGE",lo,"dates",sorted(set(re.findall(r"\d{4}/\d{2}/\d{2}",last)))[:3])
t=get("https://stellabms.xyz/thread/16288"); open("probe_thread.html","w").write(t)
