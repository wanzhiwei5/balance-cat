# 余额小猫 🐱

Windows 系统托盘 DeepSeek API 用量监控工具。常驻右下角任务栏，实时查看余额、消耗记录和消费趋势。

## 功能

- **系统托盘常驻** — 后台静默运行，左键显示面板，右键菜单操作
- **余额监控** — 定时轮询 DeepSeek API，显示账户余额
- **消耗记录** — 记录每次 API 调用消耗，按时间倒序展示
- **消费趋势** — 7 天柱状图，直观查看每日花费
- **双主题** — 深色冷调 / 浅色亮调，一键切换
- **自动刷新** — 1/5/15 分钟可选，数据自动更新
- **开机自启** — 设置页一键开启
- **低余额提醒** — 低于 ¥5 时系统通知预警

## 快速开始

```bash
# 1. 克隆项目
git clone https://github.com/yourname/余额小猫.git
cd 余额小猫

# 2. 安装依赖（推荐 uv）
uv pip install -r requirements.txt

# 3. 启动
python run.pyw
```

首次启动会弹出设置窗口，填入你的 DeepSeek API Key 即可。

## 项目结构

```
余额小猫/
├── run.pyw              # 启动入口
├── pyproject.toml        # 项目配置
├── requirements.txt      # 依赖清单
└── src/
    ├── main.py           # 主控制器
    ├── panel.py          # 数据面板 UI
    ├── chart.py          # 趋势图
    ├── tray_icon.py      # 系统托盘
    ├── api.py            # DeepSeek API 客户端
    ├── store.py          # 本地数据持久化
    ├── themes.py         # 主题定义
    ├── resources.py      # 图标资源
    ├── config_dialog.py  # 设置对话框
    └── dialogs.py        # 弹窗工具
```

## 技术栈

- Python 3.10+
- PySide6 (Qt for Python)
- httpx (异步 HTTP)
- keyring (凭据管理)
- qtawesome (图标)

## 许可证

MIT
