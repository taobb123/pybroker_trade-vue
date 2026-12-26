# 本机运行环境复原

这份说明对应当前这台 Windows 机器已经跑通的状态。新机器克隆仓库后，按下面步骤可以恢复到同样的本地运行方式。

## 当前基准

| 项目 | 版本或位置 |
| --- | --- |
| Python | 3.12.10 |
| Node.js | 22.24.0 |
| npm | 10.9.9 |
| Git | 2.56.1 |
| lib-pybroker | 1.2.14 |
| Python 锁定清单 | `runtime/requirements-lock.txt` |
| 前端锁定清单 | `A_stocks/ma_strategy_project/pybroker_integration/workflow-platform/package-lock.json` |
| Vue 控制台 | http://127.0.0.1:5173/ |
| 工作流后端 | http://127.0.0.1:8765/ |

`lib-pybroker` 必须保持 `1.2.14`。2.x 会让“做T止盈止损”失败，不要执行 `pip install -U lib-pybroker`。

本地 Vue 控制台使用 SQLite：`A_stocks/ma_strategy_project/pybroker_integration/.pybrokercache/mvp.db`。MySQL 和 TA-Lib 不是打开控制台的必要条件。

## 新机器一键复原

先安装 Git，克隆本仓库，然后在仓库根目录执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\runtime\restore-local.ps1
```

脚本会：

1. 检查或安装 Git、Python 3.12、Node.js 22
2. 创建 `A_stocks/ma_strategy_project/pybroker_integration/.venv`
3. 按锁定清单安装 Python 依赖，并核对 `lib-pybroker==1.2.14`
4. 按 `package-lock.json` 安装前端依赖
5. 注册每天 18:50 的复盘简报任务，以及 19:30 的失败重试
6. 在桌面创建“启动流控制台”快捷方式

虚拟环境目录不入库。新机器必须重新执行上述脚本，不能直接拷贝旧机器的 `.venv`。

## 启动

双击桌面快捷方式，或运行：

`A_stocks/ma_strategy_project/pybroker_integration/启动流控制台.bat`

它会打开后端 `8765` 和前端 `5173`。

## 定时任务

| 任务名 | 时间 | 作用 |
| --- | --- | --- |
| 复盘简报1850 | 每天 18:50 | 生成当日收盘复盘简报 |
| 复盘简报1930重试 | 每天 19:30 | 仅当当天 18:50 没有成功时再跑 |

非交易日脚本会直接结束。若错过 18:50，开机后会补跑。只需重新注册任务时执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\runtime\register-daily-brief-tasks.ps1
```

## 需要本机另行确认的配置

- Tushare Token：仓库内 `A_stocks/ma_strategy_project/config/settings.py`，或环境变量 `TUSHARE_TOKEN`
- 连板网 Token：环境变量 `LIANBAN_MCP_TOKEN`。当前这台机器可以在未设置时生成简报
- 不要把新的密钥写进额外的说明文件

## 不纳入版本库的内容

- `.venv/`、`venv*/`
- `__pycache__/`、`*.pyc`
- 本机临时缓存和未要求提交的运行日志
