# -*- coding: utf-8 -*-
"""
龙虎榜席位分层聚合引擎（dragon-tiger-flow）

核心规则：按榜单类型分层，层内聚合、层间不合并。
  - list_type: daily(单日榜) / three_day(三日累计榜) / abnormal(严重异常累计榜)
  - 去重键: (list_type, 披露日, 规范化席位名, 方向)
  - 累计榜与单日榜存在包含关系，严禁跨层相加，否则重复计算。

输入 JSON 结构（--input）：
{
  "query_time": "2026-12-01 16:00",
  "stocks": {
    "600410": {
      "name": "华胜天成",
      "records": [
        {"date":"2026-11-25","list_type":"daily","reason":"换手率20%",
         "side":"buy","seat":"沪股通专用","amount":14485.22},
        ...
      ]
    }
  }
}

输出 JSON 结构（--output，供 build_dashboard.py 消费）：
{
  "query_time": "...",
  "generated_at": "...",
  "stocks": {
    "600410": {
      "name": "华胜天成",
      "layers": {
        "daily": {
          "label": "单日榜", "days": 2, "records": 20,
          "buy_total": 87464.06, "sell_total": 87229.79, "net": 234.27,
          "seats": [["席位名", 买入, 卖出, 净额, 记录数], ...]  # 按净额降序
        },
        "three_day": {...},
        "abnormal": {...}
      }
    }
  }
}

依赖：仅 Python 标准库。
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime

LAYER_LABELS = {
    "daily": "单日榜",
    "three_day": "三日累计榜",
    "abnormal": "严重异常累计榜",
}
LAYER_ORDER = ["daily", "three_day", "abnormal"]


def normalize_seat(s):
    """席位名规范化：去括号备注（昨买X/昨卖X/买X/卖X）、去'证券营业部'后缀、去首尾空格。

    示例：'东方财富证券拉萨金融城南环路证券营业部' -> '东方财富证券拉萨金融城南环路'
          '机构专用(昨买1)' -> '机构专用'
    """
    s = re.sub(r"\([^)]*\)", "", s)      # 英文括号备注
    s = re.sub(r"（[^）]*）", "", s)      # 中文括号备注
    s = s.replace("证券营业部", "").strip()
    return s


def norm_list_type(v):
    """榜单类型归一：兼容中文与英文写法。"""
    if v is None:
        return "daily"
    t = str(v).strip().lower()
    if t in ("daily", "day", "单日", "单日榜", "当日"):
        return "daily"
    if t in ("three_day", "three-day", "3day", "3日", "三日", "三日累计", "三日累计榜", "连续三日"):
        return "three_day"
    if t in ("abnormal", "严重异常", "严重异常累计", "严重异常期间累计榜", "异常累计"):
        return "abnormal"
    # 未知类型按单日榜处理但保留警告
    print("[WARN] 未知榜单类型 %r，按 daily 处理" % v, file=sys.stderr)
    return "daily"


def aggregate_stock(name, records):
    """对单个标的的记录分层聚合。

    层内去重键 = (list_type, 披露日, 规范席位名, 方向) -> 金额累加。
    同键多条（如多个'机构专用'）合并求和。
    层间完全隔离，各自独立计算买入/卖出/净额。
    """
    layers_raw = {lt: defaultdict(float) for lt in LAYER_ORDER}
    layer_dates = {lt: set() for lt in LAYER_ORDER}
    layer_rec_count = {lt: 0 for lt in LAYER_ORDER}

    for r in records:
        lt = norm_list_type(r.get("list_type"))
        date = str(r.get("date") or r.get("披露日") or "").strip()
        side = str(r.get("side") or "").strip().lower()
        seat = normalize_seat(str(r.get("seat") or ""))
        amount = float(r.get("amount") or 0)
        if side in ("buy", "买", "买入", "b"):
            direction = "buy"
        elif side in ("sell", "卖", "卖出", "s"):
            direction = "sell"
        else:
            print("[WARN] 未知方向 %r（席位 %s），跳过" % (side, seat), file=sys.stderr)
            continue
        if not seat:
            print("[WARN] 空席位名，跳过记录 %r" % r, file=sys.stderr)
            continue
        key = (lt, date, seat, direction)
        layers_raw[lt][key] += amount
        layer_dates[lt].add(date)
        layer_rec_count[lt] += 1

    result = {}
    for lt in LAYER_ORDER:
        # 按席位合并（跨披露日、跨方向）
        seat_agg = defaultdict(lambda: [0.0, 0.0, 0])
        for (_lt, _date, seat, direction), amt in layers_raw[lt].items():
            if direction == "buy":
                seat_agg[seat][0] += amt
            else:
                seat_agg[seat][1] += amt
            seat_agg[seat][2] += 1
        seats = sorted(
            [[s, round(b, 2), round(sl, 2), round(b - sl, 2), n]
             for s, (b, sl, n) in seat_agg.items()],
            key=lambda x: -x[3],
        )
        buy_total = round(sum(x[1] for x in seats), 2)
        sell_total = round(sum(x[2] for x in seats), 2)
        result[lt] = {
            "label": LAYER_LABELS[lt],
            "days": len(layer_dates[lt]),
            "records": layer_rec_count[lt],
            "buy_total": buy_total,
            "sell_total": sell_total,
            "net": round(buy_total - sell_total, 2),
            "seat_count": len(seats),
            "seats": seats,
        }
    return {"name": name, "layers": result}


def check(stock_result):
    """交叉校验：各层净额 = 买入合计 - 卖出合计。返回是否全部通过。"""
    ok = True
    for lt, lyr in stock_result["layers"].items():
        if abs(lyr["net"] - (lyr["buy_total"] - lyr["sell_total"])) > 0.01:
            print("[FAIL] %s 层净额校验不通过" % lyr["label"], file=sys.stderr)
            ok = False
    return ok


def main():
    ap = argparse.ArgumentParser(description="龙虎榜席位分层聚合引擎")
    ap.add_argument("--input", required=True, help="输入 JSON 文件路径")
    ap.add_argument("--output", required=True, help="输出 JSON 文件路径")
    args = ap.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    out = {
        "query_time": data.get("query_time", ""),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "stocks": {},
    }
    for code, stock in data.get("stocks", {}).items():
        r = aggregate_stock(stock.get("name", code), stock.get("records", []))
        if not check(r):
            print("[ERROR] %s 校验失败，终止" % code, file=sys.stderr)
            sys.exit(2)
        out["stocks"][code] = r

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    # 控制台摘要
    for code, stock in out["stocks"].items():
        for lt in LAYER_ORDER:
            lyr = stock["layers"][lt]
            if lyr["records"]:
                print("%s %s %s | %s | 买%.2f 卖%.2f 净%+.2f 万 | %d席位 %d记录"
                      % (code, stock["name"], lyr["label"],
                         "%d日" % lyr["days"], lyr["buy_total"], lyr["sell_total"],
                         lyr["net"], lyr["seat_count"], lyr["records"]))
    print("written:", args.output)


if __name__ == "__main__":
    main()
