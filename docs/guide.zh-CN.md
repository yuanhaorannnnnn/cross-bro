# CrossBro 中文说明

CrossBro 是运行在 Linux X11 上的轻量级桌面悬浮伴侣，以只读方式同时监控 **Codex Desktop**、**Antigravity Desktop** 与 **DSH Web**，提供 32×32 像素宠物、统一分宠物提示音、长程任务庆祝以及全键盘对话级跳转。

## 快速开始

### 环境要求
- Linux X11 桌面（Ubuntu GNOME X11 实测）
- Python 3.10+ 且已安装 `PyQt5`
- 可选：`wmctrl`（窗口/会话跳转）、`paplay` / `pw-play` / `aplay`（宠物提示音）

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

- **三端只读探测**：每 2.5 秒在后台线程只读轮询 Codex（`state_5.sqlite` + rollout 尾部）、Antigravity（`conversation_summaries.db` + `transcript.jsonl` 尾部）、DSH（`session_projcache` + `session_auto_resume.json`）。
- **对话级精准跳转**：
  - **Codex Desktop**：通过 `codex://threads/<tid>`（已装 `cross-at` 时优先复用快速侧栏跳转）直达具体线程。
  - **Antigravity Desktop**：本机装有 `cross-at` 时复用 `antigravity-mentions/jump.py` 直达具体 `/c/<cid>` 对话，否则自动降级为窗口置顶。
  - **DSH Web**：优先直接聚焦你已打开的 DeepSeek Harness 浏览器窗口（不重复新开标签页）；仅当未找到浏览器窗口时才打开 `http://127.0.0.1:3080/?codexSession=<sessionId>`。
- **今日完成计数 & 长程任务彩蛋**：自动记录每日各端完成轮次（面板顶部 `今日 ✓ N`），单次持续 ≥ 5 分钟的长程任务完成时触发金色气泡、星星特效与专属庆祝音效。

## 宠物、提示音与快捷键

- **32×32 高精像素三宠**：**柯基**、**ISAE-SUPAERO 猫头鹰**与**蓝披风皮卡丘**，支持待机、目光随鼠标转动、干活、等待确认、完成庆祝、摸头比心、蜷缩打盹等多帧动作。
- **统一提示音出口**：纯标准库合成每只宠物的专属轻音效（柯基俏皮轻汪 / 项圈小铃铛；猫头鹰温润咕咕叫 / 航空轻音；皮卡丘清脆电力轻叫 / 电光清音），右键或托盘可随时开关静音或试听。
- **双击宠物（或右键「摸摸头」）**：触发开心眯眼、爱心粒子、趣味台词和撒娇轻音。
- **全局快捷键**：
  - **`Ctrl + Alt + B`**：面板关着时弹出三端面板（隐藏中也会同步呼出宠物）；面板开着时再按一次将面板与宠物一起彻底隐藏（只想关面板保留宠物按 `Esc`）
  - **`Ctrl + Alt + O`**：原地切换宠物（不弹出面板）
- **面板内键盘操作**：`↑`/`↓`（或 `k`/`j`）在各条具体对话间切换选中，`Enter` 直达该对话，`1`/`2`/`3` 直达三端主对话，`Esc` 关闭。

## 测试

```bash
python3 -m unittest discover -s tests -v
```
