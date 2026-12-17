# -*- coding: utf-8 -*-
"""手机五项功能入口。在 mobile_lite 目录执行：python run.py <命令>。"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE / "app"
T_STOP = APP / "t_stop"
BRIEF = APP / "brief"
GROWTH = APP / "pybroker_integration"
OUTER = HERE.parent
DATA = HERE / "data"

T_INPUTS = (
    "result1_last.csv",
    "result2_last2.csv",
    "result1_walkforward.csv",
    "result2_walkforward.csv",
)
GROWTH_INPUTS = (
    "pattern_entry_mplus_rank.csv",
    "vp_combo_23_q_rank.csv",
    "pattern_entry_g_rank.csv",
    "vp_combo_23_g_rank.csv",
    "pattern_entry_scan.csv",
    "factor_growth_ranking.csv",
)


def _find_input(name: str) -> Path | None:
    for folder in (DATA, OUTER):
        path = folder / name
        if path.is_file():
            return path
    symbols = OUTER / "config" / "train_model_shift_symbols.txt"
    if name == "train_model_shift_symbols.txt" and symbols.is_file():
        return symbols
    return None


def _copy_if_missing(name: str, dest_dir: Path) -> None:
    dest = dest_dir / name
    if dest.is_file():
        return
    src = _find_input(name)
    if src is None or src.resolve() == dest.resolve():
        return
    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def _child_env() -> dict[str, str]:
    env = os.environ.copy()
    keep = []
    for part in env.get("PYTHONPATH", "").split(os.pathsep):
        if not part:
            continue
        try:
            if Path(part).resolve() == OUTER:
                continue
        except OSError:
            continue
        keep.append(part)
    env["PYTHONPATH"] = os.pathsep.join([str(APP), str(T_STOP), *keep])
    env.setdefault("PYTHONIOENCODING", "utf-8")
    _fill_tushare(env)
    return env


def _fill_tushare(env: dict[str, str]) -> None:
    if (env.get("TUSHARE_TOKEN") or "").strip():
        return
    settings = OUTER.parent / "config" / "settings.py"
    if not settings.is_file():
        return
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location("_mobile_settings", settings)
        if spec is None or spec.loader is None:
            return
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        token = str((getattr(mod, "DATA_CONFIG", None) or {}).get("tushare_token") or "").strip()
    except Exception:
        return
    if token:
        env["TUSHARE_TOKEN"] = token


def _run_script(script: Path, args: list[str]) -> int:
    if not script.is_file():
        print(f"缺少 {script}。请先在本目录运行：python assemble.py")
        return 2
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(APP),
        env=_child_env(),
    )
    return int(proc.returncode)


def cmd_clean(text: str) -> int:
    from clean.codes import filter_stock_codes

    result = filter_stock_codes(text)
    print(
        f"输入 {result['input_count']}  去重 {result['dup_skipped']}  "
        f"剔除创业板/科创/北交 {result['prefix_skipped']}  留下 {result['output_count']}"
    )
    for code in result["codes"]:
        print(code)
    return 0


def cmd_t() -> int:
    for name in T_INPUTS:
        _copy_if_missing(name, T_STOP)
    symbol_src = _find_input("train_model_shift_symbols.txt")
    symbol_dest = T_STOP / "config" / "train_model_shift_symbols.txt"
    if symbol_src is not None and not symbol_dest.is_file():
        symbol_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(symbol_src, symbol_dest)
    missing = [name for name in ("result1_last.csv", "result2_last2.csv") if not (T_STOP / name).is_file()]
    if missing:
        print("做T止盈止损需要结果1、结果2的预测价。请把下列文件放到 mobile_lite/data/ 后重试：")
        for name in missing:
            print(f"  {name}")
        print("手机上不跑线性回归训练（pybroker / numba）。预测价在电脑跑完两套训练后拷过来，这里只算高低价、买卖档和条件单。")
        return 2
    print("按已有预测价计算做T高低价、买卖档和条件单。", flush=True)
    return _run_script(T_STOP / "compute_today_prices.py", ["--no-run-training"])


def cmd_brief(day: str, self_test: bool) -> int:
    args = ["--self-test"] if self_test else []
    if day and not self_test:
        args = ["--date", day]
    return _run_script(BRIEF / "lianban_daily_brief.py", args)


def cmd_later(symbols: str) -> int:
    if not (APP / "capm" / "later_low.py").is_file():
        print("缺少稍后低点模块。请先运行：python assemble.py")
        return 2
    text = symbols.strip()
    if not text:
        print("请粘贴 6 位代码，例如：python run.py later-low --symbols 600519,000001")
        return 2
    env = _child_env()
    code = (
        "import os, sys\n"
        "from phone_bars import fetch_bars\n"
        "from capm.later_low import later_low_payload\n"
        "payload = later_low_payload(symbols=os.environ['MOBILE_SYMBOLS'], universe='paste', fetch_missing=True, fetcher=fetch_bars)\n"
        "report = payload.get('report') or {}\n"
        "rows = report.get('rows') or []\n"
        "print(payload.get('message') or f\"贴近20% {len(rows)} 只\")\n"
        "for row in rows:\n"
        "    print(f\"{row.get('symbol','')}  相似度 {row.get('similarity')}  {row.get('reason','')}\")\n"
        "missing = report.get('missing_pasted') or []\n"
        "if missing:\n"
        "    print('日线不足：' + ' '.join(missing))\n"
        "unrelated = report.get('unrelated_pasted') or []\n"
        "if unrelated:\n"
        "    print('未达0.50：' + ' '.join(unrelated))\n"
        "sys.exit(0 if payload.get('ok') else 2)\n"
    )
    env["MOBILE_SYMBOLS"] = text
    proc = subprocess.run([sys.executable, "-c", code], cwd=str(APP), env=env)
    return int(proc.returncode)


def cmd_growth(symbols: str) -> int:
    for name in GROWTH_INPUTS:
        _copy_if_missing(name, GROWTH)
    script = GROWTH / "factor_growthT_indicator.py"
    if symbols.strip():
        args = ["--symbols", symbols.strip(), "--skip-mx-push"]
    else:
        args = ["--from-upstream-top13", "--skip-mx-push"]
        print("未粘贴代码，改为读上游前13与确认建仓。名单 CSV 放在 mobile_lite/data/ 或已从电脑项目带入。")
    return _run_script(script, args)


def cmd_check() -> int:
    from clean.codes import filter_stock_codes

    sample = filter_stock_codes("600000 300001 688111 600000 000001 920001 600000.SH")
    expect = ["600000", "000001"]
    if sample["codes"] != expect or sample["dup_skipped"] != 1 or sample["prefix_skipped"] != 3:
        print(f"清洗结果不对：{sample}")
        return 1
    print("清洗工具 ok", flush=True)

    env = _child_env()
    later = r"""
import math
import numpy as np
import pandas as pd
from capm.later_low import later_low_index, score_later_low, lift_score, LIFT_TARGET
assert abs(lift_score(LIFT_TARGET) - 1.0) < 1e-9
count = 90
closes = [18.0] * count
lows = [17.0] * count
closes[40] = 12.2
lows[40] = 12.0
for index in list(range(35, 40)) + list(range(41, 46)):
    lows[index] = 14.0
    closes[index] = 14.2
second = 12.36
closes[60] = second + 0.2
lows[60] = second
for index in list(range(55, 60)) + list(range(61, 66)):
    lows[index] = second + 1.2
    closes[index] = second + 1.4
third = 12.48
closes[75] = third + 0.2
lows[75] = third
for index in list(range(70, 75)) + list(range(76, 81)):
    lows[index] = third + 1.2
    closes[index] = third + 1.4
closes[-1] = third * 1.20
lows[-1] = min(lows[-1], closes[-1] * 0.99)
frame = pd.DataFrame({
    "date": pd.bdate_range("2026-01-05", periods=count),
    "symbol": "000001",
    "open": np.array(closes) * 0.995,
    "high": np.maximum(closes, lows) * 1.01,
    "low": lows,
    "close": closes,
    "volume": np.full(count, 100.0),
})
index = later_low_index(frame)
assert index is not None
assert abs(float(frame["low"].iloc[index]) - 12.48) < 1e-9
scored = score_later_low(frame)
assert abs(scored["gain"] - 0.20) < 1e-4
assert scored["related"] is True
import capm.later_low as mod
assert "mobile_lite" in str(mod.__file__).replace("\\", "/")
print("later-low ok")
"""
    proc = subprocess.run([sys.executable, "-c", later], cwd=str(APP), env=env)
    if proc.returncode != 0:
        print("稍后低点自测失败")
        return proc.returncode

    trade = r"""
import pandas as pd
from prediction_kline_chart import compute_high_low_from_preds, t_levels_from_high_low
from compute_today_prices import build_conditional_orders
import backtest_sy_002028_threshold as shim
assert "mobile_lite" in str(shim.__file__).replace("\\", "/")
hi, lo = compute_high_low_from_preds(10, 11, 10.5, 12)
assert abs(hi - 11.25) < 1e-9 and abs(lo - 11.0) < 1e-9
levels = t_levels_from_high_low(pd.Series([hi]), pd.Series([lo]))
final = pd.concat([
    pd.DataFrame({"stock_name": ["测试"]}),
    levels.reset_index(drop=True),
], axis=1)
final["预测高价日变动中位数"] = 0.20
orders = build_conditional_orders(final)
assert len(orders) == 4
assert set(orders["条件类型"]) == {"定价条件单1", "定价条件单2", "买入定价单1", "买入定价单2"}
print("t-stop ok")
"""
    proc = subprocess.run([sys.executable, "-c", trade], cwd=str(APP), env=env)
    if proc.returncode != 0:
        print("做T公式自测失败")
        return proc.returncode

    growth = r"""
import pybroker_integration.factor_growthT_indicator as growth
assert hasattr(growth, "rank_symbols_by_growth")
assert "mobile_lite" in str(growth.__file__).replace("\\", "/")
print("growth ok")
"""
    proc = subprocess.run([sys.executable, "-c", growth], cwd=str(APP), env=env)
    if proc.returncode != 0:
        print("成长因子导入失败")
        return proc.returncode

    code = _run_script(BRIEF / "lianban_daily_brief.py", ["--self-test"])
    if code != 0:
        print("复盘简报自测失败")
        return code
    print("五项本地自测通过")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="手机轻量包：清洗、做T、复盘简报、稍后低点、成长因子")
    sub = parser.add_subparsers(dest="cmd", required=True)

    clean = sub.add_parser("clean", help="清洗股票代码：去重并剔除 300/301/688/920")
    clean.add_argument("text", nargs="*", help="6 位代码，空格或逗号分隔")

    sub.add_parser("t", help="做T止盈止损：由预测价算高低价、买卖档和条件单")

    brief = sub.add_parser("brief", help="生成一个交易日的复盘简报")
    brief.add_argument("--date", default="", help="YYYY-MM-DD，默认今天（非交易日跳过）")
    brief.add_argument("--self-test", action="store_true")

    later = sub.add_parser("later-low", help="交易部门稍后低点：粘贴代码，贴近 20% 的留下")
    later.add_argument("--symbols", default="", help="6 位代码，逗号或空格分隔")

    growth = sub.add_parser("growth", help="按成长因子排序")
    growth.add_argument("--symbols", default="", help="粘贴代码。留空则读上游前13")

    sub.add_parser("check", help="不联网，检查五项逻辑是否能在本目录跑起来")

    args = parser.parse_args(argv)
    if args.cmd == "clean":
        text = " ".join(args.text).strip()
        if not text and not sys.stdin.isatty():
            text = sys.stdin.read()
        if not text.strip():
            print("请传入代码，例如：python run.py clean 600000 300001 000001")
            return 2
        return cmd_clean(text)
    if args.cmd == "t":
        return cmd_t()
    if args.cmd == "brief":
        return cmd_brief(args.date, args.self_test)
    if args.cmd == "later-low":
        return cmd_later(args.symbols)
    if args.cmd == "growth":
        return cmd_growth(args.symbols)
    if args.cmd == "check":
        return cmd_check()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
