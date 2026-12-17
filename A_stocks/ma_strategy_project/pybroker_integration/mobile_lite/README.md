# 手机轻量包

只保留五项，整份 `mobile_lite` 拷到手机即可。页面、回测、市场中性和模型训练不在这个目录里。

桌面逻辑改过之后，在本目录重新执行 `python assemble.py`，再把目录拷走。

## 安装（Termux）

```bash
pkg install python
pip install -r requirements.txt
export TUSHARE_TOKEN=你的token
export LIANBAN_MCP_TOKEN=你的连板网token
python run.py check
```

`TUSHARE_TOKEN` 给成长因子和简报里的量化段。`LIANBAN_MCP_TOKEN` 给每个交易日复盘简报。稍后低点和代码清洗不需要这两项。稍后低点的日线用腾讯前复权，东财作为备用，不走桌面的 DataFetcher。

## 命令

```bash
python run.py clean 600000 300001 688001 000001
python run.py t
python run.py brief --date 2026-12-10
python run.py later-low --symbols 600519,000001
python run.py growth --symbols 600519,000858
```

做T在手机上只读 `result1_last.csv` 和 `result2_last2.csv`，算出高低价、买卖档和条件单。把这两个文件（以及有的话 `result1_walkforward.csv`、`result2_walkforward.csv`）放进 `data/`。线性回归训练留在电脑，手机不装 pybroker。

不带代码跑 `growth` 时，还需要上游排名表，同样放进 `data/`：`pattern_entry_mplus_rank.csv`、`vp_combo_23_q_rank.csv`、`pattern_entry_g_rank.csv`、`vp_combo_23_g_rank.csv`、`pattern_entry_scan.csv`。

复盘简报写到 `app/brief/reports/YYYY-MM-DD.md`。做T结果写到 `app/t_stop/`。成长排序写到 `app/pybroker_integration/`。
