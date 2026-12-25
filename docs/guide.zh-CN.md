# CrossBro 中文说明

CrossBro 是运行在 Linux X11 上的轻量级桌面悬浮伴侣，用来以只读方式同时盯着 **Codex Desktop**、**Antigravity Desktop** 与 **DSH Web** 三个 harness 的运行状态，提供动作/气泡提醒和全键盘一键切窗。

## 快速开始

### 环境要求
- Linux X11 桌面（Ubuntu GNOME X11 实测）
- Python 3.10+ 且已安装 `PyQt5`
- 可选：`wmctrl`（用于点击/回车跳转到对应窗口）

### 本地运行
```bash
git clone https://github.com/yuanhaorannnnnn/cross-bro.git
cd cross-bro
python3 run.py
```

### 安装为 `systemd --user` 开机自启服务
```bash
./scripts/install-systemd.sh
# 或显式指定带 PyQt5 的 Python：
./scripts/install-systemd.sh /path/to/python3
```

常用控制命令：
```bash
systemctl --user status cross-bro.service
systemctl --user restart cross-bro.service
systemctl --user stop cross-bro.service
./scripts/uninstall-systemd.sh
```

## 工作原理

- **Codex Desktop**：只读读取 `~/.codex/state_5.sqlite`（`?mode=ro`）+ 最近 15 个未归档会话的 rollout JSONL 尾部事件。
- **Antigravity Desktop**：只读读取 `~/.gemini/antigravity/conversation_summaries.db`（`?mode=ro`）+ 最近 20 个顶层会话的 `transcript.jsonl` 尾部。
- **DSH Web**：只读读取 `~/.dsh/storages/session_projcache/sessions/*.json` 与 `session_auto_resume.json`（最近 20 个会话）。
- **状态聚合优先级**：`等你确认` > `运行中` > `刚完成`（完成后的 20 秒高亮）> `空闲` > `未运行`。
- **提醒机制**：检测到 `运行中 → 空闲` 或进入 `等你确认` 时，宠物会跳动、冒气泡并亮起未读角标；脚下胶囊常驻 `C · A · D` 状态灯。

## 宠物与快捷键

### 全局快捷键（X11）
- **`Ctrl + Alt + P`**：唤出 / 隐藏三端状态面板（唤出时自动聚焦面板并选中最紧急的 harness）
- **`Ctrl + Alt + O`**：原地切换宠物（**柯基** ↔ **ISAE-SUPAERO 猫头鹰**），不弹出面板

### 面板内纯键盘操作
- **`↑` / `↓`**（或 `k` / `j`）：在 Codex / Antigravity / DSH 之间切换选中项
- **`Enter` / `Space`**：立即跳转到选中的 harness 窗口并收起面板
- **`1` / `2` / `3`**：直接跳转到第 1/2/3 个 harness
- **`Esc`**（或再按 `Ctrl + Alt + P`）：关闭面板

### 鼠标操作
- **左键点宠物**：展开 / 收起面板
- **左键拖拽**：移动到屏幕任意位置（自动保存至 `~/.config/cross-bro/config.json`）
- **左键点提醒气泡**：直接跳转到触发提醒的 harness 窗口
- **右键 / 托盘图标**：换宠、临时显隐宠物、置顶开关、退出

## 测试

```bash
python3 -m unittest discover -s tests -v
```
