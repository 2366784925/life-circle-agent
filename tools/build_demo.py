"""从 data/processed 的真实体检结果生成 docs/index.html（单文件、无外部依赖）。"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "docs" / "index.html"

CATS = ["医疗", "教育", "商业", "文体", "交通", "社区服务"]


def load(name):
    with open(PROC / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def integer(value):
    number = num(value)
    return int(number) if number is not None else 0


metrics = load("metrics_raw.csv")
summary = load("summary.csv")

summ = {row["小区名称"]: row for row in summary}
grouped = {}
for row in metrics:
    grouped.setdefault(row["小区名称"], []).append(row)

data = []
for name, rows in grouped.items():
    s = summ.get(name, {})
    items = []
    for cat in CATS:
        row = next((r for r in rows if r["设施类别"] == cat), None)
        if row is None:
            continue
        items.append(
            {
                "cat": cat,
                "near": num(row["最近距离_m"]),
                "need": integer(row["要求数量"]),
                "n500": integer(row["500m内"]),
                "n1000": integer(row["1000m内"]),
                "n1500": integer(row["1500m内"]),
                "status": row["是否达标"],
                "nearName": row["最近设施"] or "",
                "count": integer(row["有效POI数"]),
            }
        )
    data.append(
        {
            "name": name,
            "total": integer(s.get("体检项数")) or len(items),
            "ok": integer(s.get("达标数")),
            "warn": integer(s.get("预警数")),
            "miss": integer(s.get("缺失数")),
            "rate": num(s.get("达标率")),
            "cover": num(s.get("覆盖率_500m")),
            "avg": num(s.get("平均最近距离_m")),
            "weak": s.get("短板项") or "",
            "items": items,
        }
    )

rates = [c["rate"] for c in data if c["rate"] is not None]
avg_rate = round(sum(rates) / len(rates), 4) if rates else 0

payload = json.dumps(data, ensure_ascii=False, indent=None, separators=(",", ":"))

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>15 分钟生活圈体检 · 长春 20 个小区</title>
<style>
  :root{
    --ink:#16181d; --muted:#6b7280; --line:#e5e7eb; --bg:#f5f6f8;
    --ok:#0f766e; --ok-bg:#e6f4f1; --warn:#b45309; --warn-bg:#fdf2e2;
    --miss:#b91c1c; --miss-bg:#fdeaea; --accent:#0f766e;
  }
  *{box-sizing:border-box;}
  body{
    margin:0; background:var(--bg); color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
    line-height:1.6; -webkit-font-smoothing:antialiased;
  }
  .wrap{max-width:920px; margin:0 auto; padding:0 20px 64px;}
  header{padding:56px 0 28px;}
  .eyebrow{font-size:12px; letter-spacing:.18em; color:var(--accent); text-transform:uppercase; margin-bottom:10px;}
  h1{font-size:34px; line-height:1.25; margin:0 0 12px; letter-spacing:-.02em;}
  .lede{color:var(--muted); font-size:15px; margin:0;}
  .divider{height:1px; background:var(--line); margin:28px 0;}
  .picker{display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:22px;}
  .picker label{font-size:13px; color:var(--muted);}
  select{
    appearance:none; font:inherit; font-size:15px; padding:10px 38px 10px 14px;
    border:1px solid var(--line); border-radius:10px; background:#fff;
    background-image:url("data:image/svg+xml;charset=utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%236b7280' stroke-width='1.6' fill='none' stroke-linecap='round'/%3E%3C/svg%3E");
    background-repeat:no-repeat; background-position:right 14px center; cursor:pointer; min-width:200px;
  }
  select:focus{outline:2px solid rgba(15,118,110,.35); outline-offset:1px;}
  .cards{display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin-bottom:22px;}
  .card{background:#fff; border:1px solid var(--line); border-radius:14px; padding:18px 18px 16px;}
  .card .k{font-size:12px; color:var(--muted); margin-bottom:8px;}
  .card .v{font-size:30px; font-weight:650; letter-spacing:-.02em;}
  .card .v small{font-size:14px; font-weight:500; color:var(--muted); margin-left:4px;}
  .card .s{font-size:12px; color:var(--muted); margin-top:6px;}
  .panel{background:#fff; border:1px solid var(--line); border-radius:14px; overflow:hidden; margin-bottom:18px;}
  table{width:100%; border-collapse:collapse; font-size:14px;}
  th,td{text-align:left; padding:11px 14px; border-bottom:1px solid var(--line); white-space:nowrap;}
  th{font-size:12px; font-weight:600; color:var(--muted); background:#fafbfc;}
  td.num,th.num{text-align:right; font-variant-numeric:tabular-nums;}
  tbody tr:last-child td{border-bottom:none;}
  tbody tr:hover{background:#fbfcfd;}
  .cat{font-weight:600;}
  .badge{display:inline-block; font-size:12px; padding:2px 9px; border-radius:999px; font-weight:600;}
  .b-ok{color:var(--ok); background:var(--ok-bg);}
  .b-warn{color:var(--warn); background:var(--warn-bg);}
  .b-miss{color:var(--miss); background:var(--miss-bg);}
  .nearest{color:var(--muted); font-size:13px; max-width:220px; overflow:hidden; text-overflow:ellipsis;}
  .verdict{background:#fff; border:1px solid var(--line); border-left:3px solid var(--accent); border-radius:12px; padding:18px 20px; font-size:15px;}
  .verdict .label{font-size:12px; color:var(--muted); margin-bottom:8px; letter-spacing:.06em;}
  footer{margin-top:32px; padding-top:18px; border-top:1px solid var(--line); font-size:12.5px; color:var(--muted);}
  footer a{color:var(--accent); text-decoration:none;}
  footer p{margin:6px 0;}
  @media (max-width:720px){
    header{padding:34px 0 20px;}
    h1{font-size:26px;}
    .cards{grid-template-columns:1fr; gap:10px;}
    .card .v{font-size:26px;}
    .panel{overflow-x:auto;}
    table{font-size:13px;}
    th,td{padding:9px 11px;}
    .nearest, th:nth-child(2){display:none;}
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">社区尺度 · 空间体检</div>
    <h1>15 分钟生活圈体检</h1>
    <p class="lede">长春市 20 个小区 · 6 类设施 · 500 / 1000 / 1500 米三档步行半径</p>
  </header>

  <div class="divider"></div>

  <div class="picker">
    <label for="picker">选择小区</label>
    <select id="picker"></select>
  </div>

  <div class="cards">
    <div class="card">
      <div class="k">达标率</div>
      <div class="v" id="m-rate">—</div>
      <div class="s" id="m-rate-s">&nbsp;</div>
    </div>
    <div class="card">
      <div class="k">500 米覆盖率</div>
      <div class="v" id="m-cover">—</div>
      <div class="s">六类设施在 500 米内可达的比例</div>
    </div>
    <div class="card">
      <div class="k">平均最近距离</div>
      <div class="v" id="m-avg">—</div>
      <div class="s">六类设施最近一处的直线距离均值</div>
    </div>
  </div>

  <div class="panel">
    <table>
      <thead>
        <tr>
          <th>设施类别</th>
          <th>最近一处</th>
          <th class="num">最近距离</th>
          <th class="num">500m</th>
          <th class="num">1000m</th>
          <th class="num">1500m</th>
          <th>判定</th>
        </tr>
      </thead>
      <tbody id="rows"></tbody>
    </table>
  </div>

  <div class="verdict">
    <div class="label">体检结论</div>
    <div id="verdict"></div>
  </div>

  <footer>
    <p>数据来源：高德开放平台 Web 服务 API（地理编码 + 周边检索），2026 年 12 月采集，累计 3308 条有效 POI。本页为静态结果展示，数字均为本地脚本实际运行输出，非实时查询。</p>
    <p>距离为直线距离，非步行路径距离；判定阈值 500 米，交通类要求 500 米内至少 2 处，其余类别至少 1 处。</p>
    <p>20 个小区平均达标率 __AVG_RATE__。源码与计算逻辑见 <a href="https://github.com/2366784925/life-circle-agent" target="_blank" rel="noopener">github.com/2366784925/life-circle-agent</a>。</p>
  </footer>
</div>

<script>
const DATA = __DATA__;
const AVG_RATE = __AVG__;

const picker = document.getElementById('picker');
const rowsEl = document.getElementById('rows');

DATA.forEach(function (c, i) {
  const opt = document.createElement('option');
  opt.value = String(i);
  opt.textContent = c.name;
  picker.appendChild(opt);
});

function pct(v) {
  return (v === null || v === undefined) ? '—' : (v * 100).toFixed(1) + '%';
}
function meters(v) {
  return (v === null || v === undefined) ? '—' : Math.round(v) + '<small> m</small>';
}
function badge(status) {
  if (status === '达标') return '<span class="badge b-ok">达标</span>';
  if (status === '预警') return '<span class="badge b-warn">预警</span>';
  return '<span class="badge b-miss">缺失</span>';
}

function verdict(c) {
  const okCats = c.items.filter(function (x) { return x.status === '达标'; }).map(function (x) { return x.cat; });
  const bad = c.items.filter(function (x) { return x.status !== '达标'; });
  let t = c.name + ' 在 ' + c.total + ' 项体检中达标 ' + c.ok + ' 项';
  if (okCats.length) t += '，' + okCats.join('、') + ' 均在 500 米内可达';
  if (bad.length) {
    const b = bad[0];
    if (b.near !== null && b.near > 500) {
      t += '。短板在' + b.cat + '：最近一处为「' + b.nearName + '」，直线距离 ' + Math.round(b.near) + ' 米，超出 500 米阈值 ' + Math.round(b.near - 500) + ' 米';
    } else if (b.near !== null) {
      t += '。短板在' + b.cat + '：500 米内仅 ' + b.n500 + ' 处，未达到要求的 ' + b.need + ' 处';
    } else {
      t += '。短板在' + b.cat + '：检索范围内无有效设施';
    }
    if (bad.length > 1) t += '；另有 ' + (bad.length - 1) + ' 类同样未达标';
  } else {
    t += '，六类设施全部达标';
  }
  return t + '。';
}

function render(i) {
  const c = DATA[i];
  const rateDiff = (c.rate !== null) ? (c.rate - AVG_RATE) * 100 : 0;
  const diffText = Math.abs(rateDiff) < 0.05
    ? '与 20 个小区平均水平持平'
    : (rateDiff > 0 ? '高于 20 个小区平均 ' : '低于 20 个小区平均 ') + Math.abs(rateDiff).toFixed(1) + ' 个百分点';

  document.getElementById('m-rate').innerHTML = pct(c.rate);
  document.getElementById('m-rate-s').textContent = c.ok + ' / ' + c.total + ' 项达标 · ' + diffText;
  document.getElementById('m-cover').innerHTML = pct(c.cover);
  document.getElementById('m-avg').innerHTML = meters(c.avg);

  rowsEl.innerHTML = c.items.map(function (x) {
    return '<tr>'
      + '<td class="cat">' + x.cat + '</td>'
      + '<td class="nearest">' + (x.nearName || '—') + '</td>'
      + '<td class="num">' + (x.near === null ? '—' : Math.round(x.near) + ' m') + '</td>'
      + '<td class="num">' + x.n500 + '</td>'
      + '<td class="num">' + x.n1000 + '</td>'
      + '<td class="num">' + x.n1500 + '</td>'
      + '<td>' + badge(x.status) + '</td>'
      + '</tr>';
  }).join('');

  document.getElementById('verdict').textContent = verdict(c);
}

picker.addEventListener('change', function () { render(Number(picker.value)); });
render(0);
</script>
</body>
</html>
"""

html = (
    TEMPLATE.replace("__DATA__", payload)
    .replace("__AVG__", str(avg_rate))
    .replace("__AVG_RATE__", pct_text := f"{avg_rate * 100:.1f}%")
)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding="utf-8")
print(f"wrote {OUT} ({len(html)} chars, {len(data)} communities, avg_rate={avg_rate})")
