"""Read one pair of measurements and flag arithmetic or protocol conflicts."""

import argparse
import json
import sys
from decimal import Decimal, DecimalException, ROUND_HALF_UP
from pathlib import Path


CONDITIONS = {
    "dataset": "数据集",
    "split": "划分",
    "protocol": "评估协议",
    "false_positives": "实际误报数",
    "timing": "计时条件",
}
FIELDS = {"name", "ap_pct", "hits", "latency_ms", *CONDITIONS}
UNITS = {"ap_pp": "AP 差值（百分点）", "hits": "命中差值（个）", "latency_ms": "耗时差值（ms）"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON 中有重名字段")
    return obj


def fields(obj, required, optional, where):
    require(isinstance(obj, dict), f"{where} 应为对象")
    require(required <= obj.keys(), f"{where} 缺少 {sorted(required - obj.keys())}")
    require(obj.keys() <= required | optional, f"{where} 含未知字段 {sorted(obj.keys() - required - optional)}")


def number(x, key):
    require(type(x) in (int, Decimal) and Decimal(x).is_finite(), f"{key} 应为有限数值")
    return Decimal(x)


def count(x, key):
    require(type(x) is int and x >= 0, f"{key} 应为非负整数")
    return x


def label(x):
    return isinstance(x, str) and bool(x.strip()) and x.isprintable()


def row(data, key):
    obj = data[key]
    fields(obj, FIELDS, set(), key)
    for k in ("name", "dataset", "split", "protocol", "timing"):
        require(label(obj[k]), f"{key}.{k} 应为非空单行文本")
    count(obj["hits"], "hits")
    count(obj["false_positives"], "false_positives")
    require(0 <= number(obj["ap_pct"], "ap_pct") <= 100, "ap_pct 应在 0 至 100 之间")
    require(number(obj["latency_ms"], "latency_ms") > 0, "latency_ms 应为正数")
    return obj


def rounded(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def check(data):
    fields(data, {"baseline", "candidate", "changes"}, {"gained", "lost", "ci95", "reported"}, "输入")
    a, b = row(data, "baseline"), row(data, "candidate")
    mismatch = [name for key, name in CONDITIONS.items() if a[key] != b[key]]
    require(not mismatch, "不能直接比较，请核对" + "、".join(mismatch))
    changes = data["changes"]
    require(isinstance(changes, list) and changes and all(map(label, changes)),
            "changes 应逐项列出实际改动")
    require(len({x.strip() for x in changes}) == len(changes), "changes 有重复项")

    ap = Decimal(b["ap_pct"]) - Decimal(a["ap_pct"])
    ms = Decimal(b["latency_ms"]) - Decimal(a["latency_ms"])
    net = b["hits"] - a["hits"]
    delta = {
        "ap_pp": ap,
        "ap_relative_pct": 100 * ap / a["ap_pct"] if a["ap_pct"] else None,
        "hits": net,
        "latency_ms": ms,
        "latency_relative_pct": 100 * ms / a["latency_ms"],
    }
    report = data.get("reported", {})
    fields(report, set(), set(delta), "reported")
    for key, value in report.items():
        actual = delta[key]
        require(actual is not None, f"{key} 的基数为零，不能报告相对变化")
        expected = actual if key == "hits" else rounded(actual)
        require(number(value, key) == expected, f"reported.{key} 与输入不符，复算应为 {expected}")

    rel = delta["ap_relative_pct"]
    rel_text = f"{rounded(rel):+}%" if rel is not None else "基数为零，未定义"
    lines = [
        f"核对方向为 {b['name']} 减去 {a['name']}。两组所填评估与计时条件一致。",
        f"AP 变化 {rounded(ap):+} 个百分点，相对变化 {rel_text}。",
        f"在 {a['false_positives']} 次误报下，命中数净变化 {net:+} 个。",
        f"耗时变化 {rounded(ms):+} ms，相对变化 {rounded(delta['latency_relative_pct']):+}%。",
    ]
    if "gained" in data or "lost" in data:
        gain, loss = count(data.get("gained"), "gained"), count(data.get("lost"), "lost")
        require(gain <= b["hits"] and loss <= a["hits"], "新增或损失超过对应组的命中总数")
        require(gain - loss == net, "新增减去损失与命中净变化不一致")
        lines.append(f"新增 {gain} 个，损失 {loss} 个，净数相符。")

    intervals = data.get("ci95", {})
    fields(intervals, set(), set(UNITS), "ci95")
    for key, unit in UNITS.items():
        if key not in intervals:
            lines.append(f"{unit}未提供区间，不能仅凭点估计声称显著。")
            continue
        pair = intervals[key]
        require(isinstance(pair, list) and len(pair) == 2, f"ci95.{key} 需要两个端点")
        lo, hi = (number(x, key) for x in pair)
        require(lo <= hi, f"ci95.{key} 端点顺序有误")
        if key == "ap_pp":
            require(-100 <= lo <= hi <= 100, "AP 差值区间超出可行范围")
        note = "包含零，不能断言有方向性差异或等效" if lo <= 0 <= hi else "不含零，仍需核对估计方法"
        lines.append(f"{unit}的 95% 区间 [{lo}, {hi}] {note}。")
    if len(changes) > 1:
        lines.append("多项改动同时发生，不能将差异单独归因于其中一项。")
    lines.append("本次只核对填入的条件和数值。原始记录、配对关系与研究结论仍需人工复核。")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="核对两组 AP、固定误报下命中数与串行耗时")
    parser.add_argument("file", type=Path, help="UTF-8 JSON 文件")
    args = parser.parse_args()
    try:
        data = json.loads(args.file.read_text(encoding="utf-8-sig"),
                          parse_float=Decimal, object_pairs_hook=unique)
        print(check(data))
    except (OSError, ValueError, DecimalException) as exc:
        print(f"核验未通过。{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
