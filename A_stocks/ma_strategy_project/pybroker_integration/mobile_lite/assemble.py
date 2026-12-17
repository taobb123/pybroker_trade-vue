# -*- coding: utf-8 -*-
"""把五项功能的业务文件拷进 mobile_lite/app，供手机整目录拷走。

源文件仍在项目里。桌面逻辑有改动时，重新运行本脚本再拷到手机。
"""
from __future__ import annotations

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent

# 目标路径相对 mobile_lite。只收这五项能跑起来的文件，不含训练、回测和页面。
GROUPS: dict[str, list[tuple[str, str]]] = {
    "清洗工具": [],
    "做T止盈止损": [
        ("compute_today_prices.py", "app/t_stop/compute_today_prices.py"),
        ("prediction_kline_chart.py", "app/t_stop/prediction_kline_chart.py"),
        ("prediction_kline_signal.py", "app/t_stop/prediction_kline_signal.py"),
        ("stock_names.py", "app/t_stop/stock_names.py"),
        ("train_model_symbols.py", "app/t_stop/train_model_symbols.py"),
    ],
    "交易日复盘简报": [
        ("lianban_daily_brief.py", "app/brief/lianban_daily_brief.py"),
        ("daily_brief_quant.py", "app/brief/daily_brief_quant.py"),
    ],
    "交易部门稍后低点": [
        ("capm/later_low.py", "app/capm/later_low.py"),
        ("capm/launch_match.py", "app/capm/launch_match.py"),
        ("capm/sources.py", "app/capm/sources.py"),
        ("capm/__init__.py", "app/capm/__init__.py"),
    ],
    "按成长因子排序": [
        ("factor_growthT_indicator.py", "app/pybroker_integration/factor_growthT_indicator.py"),
        ("steady_quality_financial.py", "app/pybroker_integration/steady_quality_financial.py"),
        ("mx_self_select.py", "app/pybroker_integration/mx_self_select.py"),
    ],
}


def copy_tree() -> list[str]:
    lines = [
        "手机包文件来源（相对 pybroker_integration）",
        "清洗工具是 Python 移植，见 clean/codes.py，对齐 workflow-platform/src/api/filterStockCodes.ts",
        "",
    ]
    copied: list[str] = []
    for title, pairs in GROUPS.items():
        lines.append(f"## {title}")
        if not pairs:
            lines.append("clean/codes.py  （由 filterStockCodes.ts 移植，手机不跑前端）")
            lines.append("")
            continue
        for src_rel, dest_rel in pairs:
            src = SOURCE / src_rel
            dest = HERE / dest_rel
            if not src.is_file():
                raise FileNotFoundError(src)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            copied.append(dest_rel)
            lines.append(f"{src_rel}  ->  {dest_rel}")
        lines.append("")
    init = HERE / "app" / "pybroker_integration" / "__init__.py"
    init.parent.mkdir(parents=True, exist_ok=True)
    init.write_text(
        "# -*- coding: utf-8 -*-\n"
        '"""手机包里的成长因子模块。不加载桌面 adapter。"""\n',
        encoding="utf-8",
    )
    (HERE / "SOURCES.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return copied


if __name__ == "__main__":
    files = copy_tree()
    print(f"已归类 {len(files)} 个业务文件到 mobile_lite/app")
