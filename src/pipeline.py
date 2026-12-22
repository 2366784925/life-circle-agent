import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd

import amap

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

CATEGORIES = {
    "医疗": {
        "types": "090000",
        "keywords": [None],
        "allow": ["医院", "诊所", "卫生院", "社区卫生", "门诊", "卫生服务"],
        "deny": ["药房", "药店", "医药", "保健", "美容", "眼镜", "动物医院", "动物诊所", "营养屋", "健康管理", "体检", "宠物", "兽医"],
        "threshold": 500,
        "min_count": 1,
    },
    "教育": {
        "types": "141200",
        "keywords": ["幼儿园|小学", "幼儿园", "小学"],
        "allow": ["幼儿园", "小学"],
        "deny": ["培训", "咨询", "教育科技", "早教", "托育", "中学", "大学", "栋", "号楼", "学区", "家属楼", "幼教集团", "幼儿学院"],
        "threshold": 500,
        "min_count": 1,
    },
    "商业": {
        "types": "060000",
        "keywords": ["菜市场|农贸市场|生鲜超市|综合超市", "超市|市场", "农贸市场"],
        "allow": ["菜市场", "农贸市场", "生鲜", "超市", "综合市场"],
        "deny": ["便利店", "烟酒", "水果店", "水果超市", "服装", "餐饮", "药店", "百货", "菜籽", "调料", "种子", "干货"],
        "rescue": ["生鲜"],
        "threshold": 500,
        "min_count": 1,
    },
    "文体": {
        "types": "110000",
        "keywords": ["公园|广场|图书馆|文化中心|体育场|体育馆", "公园", "广场", "图书馆|文化馆|体育馆"],
        "name_only": True,
        "allow": ["公园", "图书馆", "体育场", "体育馆", "文化馆", "文化中心", "文化广场", "休闲广场", "健身广场", "体育广场", "人民广场", "健身路径"],
        "deny": ["桌游", "瑜伽", "会馆", "清吧", "酒吧", "酒馆", "KTV", "网咖", "电竞", "游艺", "棋牌", "影城", "影院", "电影院", "健身工作室", "健身馆", "健身中心", "俱乐部", "游泳馆", "爬行馆", "宠物", "爬宠", "游乐", "乐园", "电玩", "鬼屋", "民宿", "老干部", "学院", "学校", "商场", "购物", "旅行社", "会所", "培训", "工作室", "美食", "百货", "商业", "高尔夫", "夜市", "旧址"],
        "threshold": 500,
        "min_count": 1,
    },
    "交通": {
        "types": "150000",
        "keywords": ["公交站|地铁站", "公交", "地铁"],
        "allow": ["公交", "地铁"],
        "deny": ["停车场", "停车", "加油站", "充电", "洗车"],
        "threshold": 500,
        "min_count": 2,
    },
    "社区服务": {
        "types": "130000|070000",
        "keywords": ["社区居委会|社区服务中心|党群服务中心", "社区", "党群"],
        "allow": ["社区", "居委会", "党群"],
        "deny": ["退役军人", "派出所", "物业", "公司", "文化服务中心", "文体", "文化活动"],
        "threshold": 500,
        "min_count": 1,
    },
}

RADII = [500, 1000, 1500]
PAGES = 3
EXCLUDE_NEAR_M = 15.0
WORKERS = 2


def keep(p, cfg):
    name = p.get("name") or ""
    tc = str(p.get("typecode") or "")
    if any(t.startswith("12") for t in tc.split("|")):
        return False
    text = name if cfg.get("name_only") else f"{name} {p.get('type') or ''}"
    if any(d in name for d in cfg["deny"]):
        if any(r in name for r in cfg.get("rescue", [])):
            return True
        return False
    return any(a in text for a in cfg["allow"])


def read_communities():
    df = pd.read_csv(RAW / "communities.csv", encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]
    return df


def fetch(name, geo, cat, cfg, city):
    kws = cfg["keywords"]
    if isinstance(kws, str):
        kws = [kws]
    if not kws:
        kws = [None]
    pois = []
    used = 1
    kw = kws[0]
    for i, k in enumerate(kws, start=1):
        raw = amap.around(
            geo["lng"],
            geo["lat"],
            keywords=k,
            types=cfg["types"],
            radius=max(RADII),
            pages=PAGES,
            city=city,
        )
        cur = [p for p in raw if keep(p, cfg) and p["distance_m"] >= EXCLUDE_NEAR_M]
        used = i
        kw = k
        if cur:
            pois = cur
            break
    for p in pois:
        p["小区名称"] = name
        p["category"] = cat
        p["关键词组"] = used
    return pois, used, kw


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = read_communities()
    city = os.getenv("AMAP_CITY", "长春")
    order = [str(x).strip() for x in df["小区名称"]]

    geos = {}
    for name in order:
        geo = amap.geocode(name, city=city)
        if geo:
            geos[name] = geo
            print(f"[geocode] {name} ok")
        else:
            print(f"[geocode] {name} failed")

    tasks = [(n, c, cfg) for n in order if n in geos for c, cfg in CATEGORIES.items()]

    def run(t):
        n, c, cfg = t
        pois, used, kw = fetch(n, geos[n], c, cfg, city)
        return n, c, pois, used, kw

    results = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for n, c, pois, used, kw in ex.map(run, tasks):
            results[(n, c)] = (pois, used, kw)

    poi_rows = []
    metric_rows = []

    for name in order:
        if name not in geos:
            continue
        print(f"[cell] {name}")
        for cat, cfg in CATEGORIES.items():
            pois, used, kw = results.get((name, cat), ([], 1, ""))
            poi_rows.extend(pois)

            dists = sorted(p["distance_m"] for p in pois)
            nearest = dists[0] if dists else None
            c500 = sum(1 for d in dists if d <= 500)
            c1000 = sum(1 for d in dists if d <= 1000)
            c1500 = sum(1 for d in dists if d <= 1500)
            within = sum(1 for d in dists if d <= cfg["threshold"])

            if nearest is None:
                status = "缺失"
            elif nearest <= cfg["threshold"] and within >= cfg["min_count"]:
                status = "达标"
            else:
                status = "预警"

            metric_rows.append(
                {
                    "小区名称": name,
                    "设施类别": cat,
                    "有效POI数": len(pois),
                    "最近距离_m": nearest,
                    "达标阈值_m": cfg["threshold"],
                    "要求数量": cfg["min_count"],
                    "阈值内数量": within,
                    "500m内": c500,
                    "1000m内": c1000,
                    "1500m内": c1500,
                    "是否达标": status,
                    "最近设施": pois[0]["name"] if pois else "",
                    "关键词组序号": used,
                    "是否换词": "是" if used > 1 else "否",
                    "实际关键词": "" if kw is None else str(kw),
                }
            )
            print(f"  [{cat}] valid={len(pois)} nearest={nearest} in500={c500} kw={used} -> {status}")

    poi_df = pd.DataFrame(poi_rows)
    metric_df = pd.DataFrame(metric_rows)

    if not poi_df.empty:
        poi_df.to_csv(OUT / "poi_all.csv", index=False, encoding="utf-8-sig")

    if metric_df.empty:
        print("no data")
        return

    metric_df.to_csv(OUT / "metrics_raw.csv", index=False, encoding="utf-8-sig")

    rows = []
    for name, g in metric_df.groupby("小区名称", sort=False):
        total = len(g)
        ok = int((g["是否达标"] == "达标").sum())
        warn = int((g["是否达标"] == "预警").sum())
        miss = int((g["是否达标"] == "缺失").sum())
        cov = int((g["500m内"] > 0).sum()) / total
        short = g[g["是否达标"] != "达标"]["设施类别"].tolist()
        rows.append(
            {
                "小区名称": name,
                "体检项数": total,
                "达标数": ok,
                "预警数": warn,
                "缺失数": miss,
                "达标率": round(ok / total, 3),
                "覆盖率_500m": round(cov, 3),
                "平均最近距离_m": round(g["最近距离_m"].dropna().mean(), 1)
                if g["最近距离_m"].notna().any()
                else None,
                "短板项": "、".join(short) if short else "无",
            }
        )
    summary = pd.DataFrame(rows)

    summary.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    try:
        with pd.ExcelWriter(OUT / "summary.xlsx", engine="openpyxl") as w:
            metric_df.to_excel(w, sheet_name="明细", index=False)
            summary.to_excel(w, sheet_name="汇总", index=False)
    except Exception as e:
        print(f"xlsx skip: {e}")

    retried = metric_df[metric_df["是否换词"] == "是"]
    rescued = retried[retried["有效POI数"] > 0]
    empty = metric_df[metric_df["有效POI数"] == 0]
    print("\n=== retry ===")
    print(f"total={len(metric_df)} retried={len(retried)} rescued={len(rescued)} still_empty={len(empty)}")
    if not retried.empty:
        print(retried[["小区名称", "设施类别", "关键词组序号", "有效POI数", "是否达标"]].to_string(index=False))

    print("\n=== summary ===")
    print(summary.to_string(index=False))
    print(f"\noutput: {OUT}")


if __name__ == "__main__":
    main()
