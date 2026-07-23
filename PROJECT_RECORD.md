# 余额小猫 — 项目全记录

> 本文档记录 DeepSeek API 用量监控工具「余额小猫」的完整制作过程，
> 包括设计思路、实现原理、踩过的坑和解决方案。
> 用于面试复盘和知识沉淀。

---

## 目录

1. [项目背景与动机](#1-项目背景与动机)
2. [技术选型](#2-技术选型)
3. [整体架构](#3-整体架构)
4. [核心模块详解](#4-核心模块详解)
5. [数据流与原理](#5-数据流与原理)
6. [踩坑记录](#6-踩坑记录)
7. [重构历程](#7-重构历程)
8. [如果重新做会怎么改进](#8-如果重新做会怎么改进)

---

## 1. 项目背景与动机

### 1.1 为什么做这个

DeepSeek V4 发布后，日常高频使用其 API（编码、写作、自动化）。但有个痛点：

- 查余额要打开浏览器 → 登录 DeepSeek 官网 → 进控制台
- 不知道今天花了多少钱，没有实时反馈
- 不知道哪个模型（Flash / Pro）消耗占比更大
- 没有消费趋势图，无法判断用量是否异常

市面上也没有现成的 DeepSeek 用量监控桌面工具，决定自己写一个。

### 1.2 核心需求

1. **系统托盘常驻** — 开机自启，后台静默运行，不占用任务栏
2. **一键查看余额** — 左键托盘图标弹出面板，显示余额、今日消耗、本月累计
3. **消耗趋势** — 7 天柱状图，直观展示每日花费
4. **模型拆分** — 区分 V4 Flash 和 V4 Pro 的消耗占比（后因 API 限制改为可选功能）
5. **自动刷新** — 可配置的轮询间隔（1/5/15 分钟）
6. **主题切换** — 深色 / 浅色双主题

---

## 2. 技术选型

| 决策 | 选择 | 理由 |
|------|------|------|
| 语言 | Python 3.10+ | 开发效率高，生态成熟 |
| GUI 框架 | PySide6 (Qt for Python) | 原生系统托盘支持（QSystemTrayIcon），无需额外库 |
| 图表 | QtCharts（内置） | 不需要引入 matplotlib，减少打包体积 |
| HTTP | httpx | 同步/异步双模式，连接池，超时控制 |
| 凭据存储 | keyring | 调用 Windows Credential Manager，非明文存储 |
| 图标 | qtawesome | Font Awesome 矢量图标，无需 png 资源 |
| 包管理 | uv | 比 pip 快 10-20 倍，锁文件精确 |

**为什么不选 Electron：**
- 一个 PySide6 程序打包后 ~50MB，Electron ~200MB+
- 系统托盘支持 Qt 原生，Electron 需要额外模块
- 个人桌面工具，不需要 Web 技术栈

---

## 3. 整体架构

### 3.1 文件结构

```
余额小猫/
├── run.pyw                 # 启动入口（无终端窗口）
├── pyproject.toml          # 项目元数据 + 依赖
├── requirements.txt        # 依赖清单
└── src/
    ├── __init__.py
    ├── main.py             # 主控制器，协调各模块
    ├── panel.py            # 数据面板 UI（核心）
    ├── chart.py            # 7 天消耗趋势柱状图
    ├── tray_icon.py        # 系统托盘图标 + 右键菜单
    ├── api.py              # DeepSeek API 客户端
    ├── store.py            # 本地数据持久化（JSON）
    ├── themes.py           # 双主题定义
    ├── resources.py        # 内嵌 SVG 图标
    ├── config_dialog.py    # 设置对话框
    └── dialogs.py          # 弹窗工具（修复 QMessageBox 样式）
```

### 3.2 分层设计

```
┌─────────────────────────────────────────────┐
│                  main.py                     │
│           主控制器（协调层）                    │
│  QTimer 驱动轮询 + 信号连接 + 生命周期管理      │
├──────────┬──────────┬──────────────────────┤
│ panel.py │chart.py  │   tray_icon.py       │
│ 数据面板  │ 趋势图   │   系统托盘 + 右键菜单   │
├──────────┴──────────┴──────────────────────┤
│              store.py + api.py              │
│          数据层（JSON 持久化 + API 调用）      │
└─────────────────────────────────────────────┘
```

**关键设计原则：**

- **信号/槽解耦** — panel 发出的 refresh_clicked 信号由 main 接收，main 再调用 api 和 store，panel 不直接操作网络
- **数据驱动 UI** — store 层变化后，main 调用 panel.update_display() 刷新界面
- **配置分离** — 主题、API Key、刷新间隔各自独立存储

---

## 4. 核心模块详解

### 4.1 store.py — 余额快照与消耗事件

这是整个项目的数据核心。设计思路是：**DeepSeek 没有提供历史用量 API，只能通过余额变化推算消耗。**

#### 余额快照（BalanceSnapshot）

每次轮询时记录一条快照：
```python
@dataclass
class BalanceSnapshot:
    timestamp: str       # ISO-8601
    total_balance: float # 当前余额
```

#### 消耗事件（ConsumptionEvent）

两条相邻快照间余额减少了 → 生成一条消耗事件：
```python
@dataclass
class ConsumptionEvent:
    timestamp: str       # 消耗发生时间
    amount: float        # 本次消耗金额
    balance_after: float # 消耗后余额
```

#### 关键算法：快照差分法

```python
def add_snapshot(self, balance):
    snap = BalanceSnapshot(timestamp=now, total_balance=balance)
    self._snapshots.append(snap)
    
    # 对比上一条快照，产生事件
    if len(self._snapshots) >= 2:
        diff = prev_balance - balance
        if 0 < diff <= 50:  # 排除充值（余额增加）和数据断层
            self._events.append(ConsumptionEvent(...))
```

**为什么阈值设 50？** 因为测试时手动写入了 100→27 的假数据，单次暴跌 73 被识别为数据断层而忽略。

#### get_effective_days()

```python
def get_effective_days(self):
    """返回有消耗数据的日期列表，零值基线跳过。"""
```

一开始这个函数返回**仅当天**的数据，但 `QLineSeries` 只有 1 个点时不渲染任何东西，导致图表空白。后来改为固定 7 天连续窗口。

### 4.2 api.py — API 客户端

```python
BASE_URL = "https://api.deepseek.com"

class ApiClient:
    def fetch_balance(self) -> BalanceInfo:
        """GET /user/balance"""
```

DeepSeek 官方文档确认的**唯一**余额查询端点。返回格式：

```json
{
  "is_available": true,
  "balance_infos": [{
    "currency": "CNY",
    "total_balance": "110.00",
    "granted_balance": "10.00",
    "topped_up_balance": "100.00"
  }]
}
```

`total_balance = granted_balance + topped_up_balance`。但这里有个坑：如果赠送余额过期，total_balance 会下降，**被误判为 API 消耗**。最终加了 `diff <= 50` 的保护阈值。

### 4.3 panel.py — 数据面板

这是 UI 核心，也是**重构次数最多的文件**（前后重写了 5 次以上）。

#### 布局结构（最终版）

```
┌─ 标题栏（40px，可拖拽）──────────────┐
│  余额小猫     [🔄] [🌙] [⚙] [✕]    │
├─ 滚动内容 ──────────────────────────┤
│  ┌─ 余额卡片 ───────────────────┐   │
│  │  ¥23.48                       │   │
│  │  账户余额    ● 可用            │   │
│  │  ┌──────┐  ┌──────┐         │   │
│  │  │¥3.62 │  │¥3.62 │         │   │
│  │  │当日消耗│  │本月消费│        │   │
│  │  └──────┘  └──────┘         │   │
│  └────────────────────────────┘   │
│                                    │
│  最近消耗                          │
│  ┌─ 滚动区 ──────────────────┐    │
│  │ 12:02  API 调用  ¥0.07   │    │
│  │ 08:31  API 调用  ¥0.03   │    │
│  │ ...                       │    │
│  └───────────────────────────┘    │
│                                    │
│  消耗趋势                  合计 ¥3.62│
│  ┌─ 柱状图 ──────────────────┐    │
│  │  ██                        │    │
│  │  ██ ██                     │    │
│  │  ██ ██ ██  ██             │    │
│  │  ───────────────────       │    │
│  │  06/03  06/05  06/07  06/09│    │
│  └───────────────────────────┘    │
├───────────────────────────────────┤
│  [1分钟 ▼]        上次 12:30:45  │
└───────────────────────────────────┘
```

#### 无边框窗口拖拽

```python
self._title_bar.mousePressEvent = self._title_mouse_press
self._title_bar.mouseMoveEvent = self._title_mouse_move
```

踩坑：一开始把鼠标事件绑在整个 `DataPanel` 上，但子控件（按钮、滚动区）会拦截事件，导致只有点击空白处才能拖动。修复：把事件绑定在**标题栏 QFrame** 上。

#### 点击外部自动隐藏

```python
QApplication.instance().focusChanged.connect(self._on_focus_changed)
```

监听全局焦点变化，如果新焦点不在面板内 → 自动隐藏。

### 4.4 chart.py — 消耗趋势柱状图

#### 数据聚合逻辑

```python
for i in range(6, -1, -1):  # 最近 7 天
    d = today - timedelta(days=i)
    total = sum(e.amount for e in events if e.timestamp.startswith(d.isoformat()))
```

#### 坐标轴自适应

```python
candidates = [0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]
for step in candidates:
    if step * (target_ticks - 1) >= mx * 1.3:
        return step, target_ticks
```

选择最小的候选步长使得 max_value ≈ step × 4（5 个刻度）。

### 4.5 themes.py — 双主题系统

使用 dataclass 定义主题：

```python
@dataclass
class Theme:
    name: str
    bg0: str      # 背景渐变起始
    bg1: str      # 背景渐变终止
    card: str     # 卡片背景
    accent: str   # 强调色
    text: str     # 主文字
    sec: str      # 辅助文字
    ...
```

深色冷调（默认）：`bg0="#121212"`, `accent="#2979FF"`
浅色亮调：`bg0="#F5F6F8"`, `accent="#4A6CF7"`

切换原理：`_apply_theme(th)` 方法遍历所有 UI 元素，用 `setStyleSheet` 重新设置颜色值。

### 4.6 tray_icon.py — 系统托盘

| 状态 | 图标颜色 | Tooltip |
|------|---------|---------|
| 余额正常（¥10+） | 蓝色猫脸 | 余额: ¥23.48 / 今日: ¥3.62 |
| 余额偏低（¥5-10） | 黄色猫脸 + ! | 余额偏低 |
| 余额危险（<¥5） | 红色猫脸 | 余额不足 + 系统通知 |
| API 失败 | 红色半透明 | 连接错误 |

---

## 5. 数据流与原理

### 5.1 定时轮询流程

```
QTimer（每 5 分钟）
  ↓
_refresh_data()
  ├─ api.fetch_balance()        ← HTTP 请求 /user/balance
  ├─ store.add_snapshot()       ← 记录余额快照 + 自动生成事件
  ├─ panel.update_display()     ← 刷新 UI
  ├─ chart.refresh()            ← 重建柱状图
  └─ tray.set_balance_status()  ← 更新托盘图标 + tooltip
```

### 5.2 首次启动流程

```
run.pyw
  → main()
    → QApplication(sys.argv)
    → DeepSeekWatcher(app)
      → load_api_key()          ← 从 keyring 读取
      → 无 Key → ConfigDialog() ← 弹出设置窗口
      → 有 Key → QTimer.start()
      → tray.show()
      → panel.show()            ← 自动弹出面板
      → _refresh_data()         ← 首次数据拉取
```

### 5.3 消耗计算原理（关键）

```
轮询时间线：
T1: 余额 100.00  → 记录快照
T2: 余额 99.50   → 记录快照 + 生成事件 (100-99.5=0.5)
T3: 余额 99.50   → 记录快照（diff=0，无事件）
T4: 余额 101.00  → 记录快照（diff=-1.5，充值，忽略）
T5: 余额 99.00   → 记录快照 + 生成事件 (101-99=2.0)

今日消耗 = 0.5 + 2.0 = ¥2.50
```

**局限：**
- 跨天使用：如果早上用了一些，下午才开工具，早上的消耗无法追溯
- 精度 = 轮询间隔，间隔内多次调用合并为一条事件

---

## 6. 踩坑记录

### 坑 1：QPixmap 必须在 QApplication 之后创建

**现象：** 导入 `resources.py` 时报错 `QPixmap: Must construct a QGuiApplication before a QPixmap`

**原因：** `resources.py` 在模块加载时立即创建 `QIcon`，但此时 `QApplication` 还没初始化。

**修复：** 改为懒加载——`_ensure_icons()` 在第一次调用时才创建图标，此时 QApplication 已经存在。

### 坑 2：Qt 样式表传播机制

**现象：** 给容器设背景色 → 内部所有子控件文字消失。

**原因：** Qt 中 `setStyleSheet("background: red")`（无选择器）会传播给所有子控件，子 QLabel 被覆盖了 `background`。

**修复：** 必须用选择器限定作用域——`QFrame#ec { background: red }`。

### 坑 3：`#ec {}` 选择器不生效

**现象：** 用了 `#ec {}` 选择器但容器样式不变。

**原因：** Qt 样式表选择器需要带上类名，纯 `#id` 选择器在 Qt 中不支持。

**修复：** `QFrame#ec {}` 而非 `#ec {}`。

### 坑 4：QLineSeries 单点不渲染

**现象：** 图表只有 1 天有数据时，折线看不见。

**原因：** `QLineSeries` 需要至少 2 个点才能画出线段，1 个点不渲染任何东西。

**修复：** 固定显示 7 天连续日期（含零值日），确保始终有 7 个数据点。

### 坑 5：QBarSet 数据更新后不渲染

**现象：** `barset.remove(0, count)` + `barset.append(new_vals)` 后柱子不更新。

**原因：** 在某些 Qt 版本中，`QBarSet.remove()` 后的 `append()` 可能不会触发重绘。

**修复：** 改为重建 `QBarSet`（`series.clear()` + `series.append(new_set)`），或者复用 barset 但确保 `setColor()` 在 `append()` 之后调用。

### 坑 6：Y 轴刻度漂移

**现象：** 数据只有 ¥3，Y 轴显示 0, 100, 200…1000

**原因：** `_nice_step()` 函数中 `while` 循环导致 ticks 数量膨胀（从 5 个变成了 42 个）

**修复：** 使用**候选步长列表** `[0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]`，选择第一个满足 `step * 4 >= max` 的步长。

### 坑 7：主题切换时部分元素残留旧色

**现象：** 切换到浅色主题后，标题栏按钮还是深色。

**原因：** `_apply_theme` 只更新了有显式引用的元素，但 `self._header_btns` 里的按钮样式没覆盖。

**修复：** 存直接引用（`self._title`、`self._hbtns`），逐个覆盖。避免使用 `findChildren()` 这种不可靠的方式。

### 坑 8：QMessageBox 文字不可见

**现象：** 弹窗显示纯黑/纯白，文字看不到。

**原因：** 父窗口的 QSS 样式传播到了 QMessageBox，文字色和背景色相同。

**修复：** 自定义 `dialogs.py`，在创建 QMessageBox 时显式设置样式表。

### 坑 9：batch 文件中文乱码

**现象：** 双击 `启动.bat` 报错 "不是内部或外部命令"。

**原因：** `chcp 65001` 切换到 UTF-8 后，中文 `echo` 乱码导致批处理解析错误。

**修复：** 去掉中文 `echo`，只用 ASCII 字符。VBS 脚本也遇到类似问题——改用英文标识符。

### 坑 10：数据处理层的「今日消耗」一直是 0

**现象：** 程序刚启动时，今日消耗显示 ¥0.00。

**原因：** 当时用 `first_snapshot_of_day - last_snapshot`，但只有一条快照时差值为 0。且中途充值会导致计算错误。

**修复：** 改为**相邻快照间余额减少值累加**——只累计减少的差值，忽略增加的（充值）。

### 坑 11：测试数据污染

**现象：** 本月消费显示 ¥72.42，但实际只花了 ¥5.29。

**原因：** 验证代码时写入了假快照（100.0 → 99.5），然后真实的余额（27.6）被加进来，累加算法把 99.5→27.6 的 ¥71.9 也算进去了。

**修复：** 单次暴跌超过 ¥50 自动忽略，并教用户删除 `snapshots.json` 清空测试数据。

---

## 7. 重构历程

这个项目经历了多次推倒重来，每个版本的取舍都有原因。

### V1：初始版（平衡监控模式）

最初的 UI 是标准的仪表盘风格：
- 余额卡片 + 环形进度条 + 绿色状态标签（三重冗余）
- 今日消耗 / 本月累计 / V4 Flash / V4 Pro 四张卡片
- 7 天折线趋势图

**问题：** 用户说 UI "太普通"，要求重做 UI。

### V2：深色亚克力风格

- 深蓝渐变背景，半透明卡片
- 圆环余额进度条
- QtCharts 折线 + 面积填充

**问题：** 用户提出更尖锐的批评——这个面板"按错了尺子"。

### V3：异常检测模式（用户提出的方案）

用户写了一篇详细的分析，核心观点：
- 用户是**偶发调用**模式，不是每天用 ¥ 做精细追踪
- "今日消费 ¥0.81 = 本月累计 ¥0.81" 不是数据问题，是**度量选错了**
- 去掉所有零值凝视的指标

改为三个卡片：
```
┌─ 余额状态 (正常) ──────────────────┐
│  ¥27.29  |  可支撑 32 天 (均) / 6 天 (峰)  │
└────────────────────────────────────────┘
┌─ 最近调用 ─────────────────────────┐
│ 12:02  V4 Pro    2,301 tok  ¥0.18  │
└────────────────────────────────────────┘
┌─ 调用趋势 (仅有效日期) ───────────┐
└────────────────────────────────────────┘
```

### V4：frontend-design 主题系统

用户要求用 `frontend-design skill` 美化 UI：
- 6 套亮色主题（Ocean / Sunset / Mint / Sakura / Lemon / Midnight）
- 主题切换下拉框
- QtCharts 暗色背景适配

**问题：** 样式表传播bug / 主题切换部分元素不更新 / 6 套主题维护成本高 → 用户要求回退

### V5：双主题现代化版

回到两套主题（深色冷调 + 浅色亮调），使用 Theme dataclass 管理颜色，_apply_theme 全量刷新。

**这是最终稳定的版本。**

### 重构经验总结

| 改动 | 触发原因 |
|------|---------|
| 余额大数字 38px→32px | 面板缩小到 380×410 |
| 折线图→柱状图 | 用户要求柱状图更直观 |
| EventRow QFrame→HTML QLabel | Qt 样式传播导致文字消失 |
| QLineSeries 7天→get_effective_days→7天 | 单点不渲染 / 用户要求连续日期 |
| _nice_step 对数算法→候选列表 | Y轴刻度漂移到 42 个 |
| 启动文件夹 .bat→注册表 | 开机自启不生效 |
| QMessageBox→dialogs.py | 弹窗文字不可见 |
| findChildren→直接引用 | 主题切换部分元素残留 |

---

## 8. 如果重新做会怎么改进

### 技术层面

1. **一开始就用 `QFrame#name {}` 选择器**
   - 避免后续所有样式传播 bug
   - 省去至少 3 次重写 panel.py

2. **主题系统一次到位**
   - Theme dataclass + _apply_theme 直接引用
   - 不要 6 套主题，2 套（深/浅）足够

3. **测试先行**
   - `pytest store.py` 覆盖快照差分逻辑
   - 可视化测试：截图对比主题切换前后

### 功能层面

1. **打包成 exe**
   - Nuitka 或 PyInstaller 打包单文件
   - 用户免装 Python，双击即用

2. **本地代理模式**
   - 工具作为 HTTP 代理，拦截 API 请求
   - 精确追踪模型级用量（V4 Flash / Pro 分开统计）

3. **国际化**
   - 日文/英文界面支持
   - 因为 DeepSeek 有大量日本用户

---

## 附录：关键文件说明

| 文件 | 职责 | 代码行数 |
|------|------|---------|
| `panel.py` | 数据面板 UI + 设置页 | ~720 行 |
| `store.py` | 本地数据持久化 | ~200 行 |
| `chart.py` | 柱状图 | ~130 行 |
| `main.py` | 主控制器 | ~160 行 |
| `api.py` | API 客户端 | ~80 行 |
| `themes.py` | 双主题定义 | ~70 行 |
| `tray_icon.py` | 系统托盘 | ~80 行 |
| `resources.py` | 图标加载 | ~100 行 |
| `dialogs.py` | 弹窗工具 | ~100 行 |
| `config_dialog.py` | 设置对话框 | ~170 行 |

---

*记录于 2026 年 6 月*
