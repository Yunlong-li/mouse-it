# MouseIt 鼠标指针工坊

> 一个用于 Windows 10/11 的鼠标指针样式自定义工具 —— 像系统的「鼠标属性 → 指针」一样替换全局光标方案，但支持**导入任意图片、可视化挑热点、内置 5 套预设**，一键应用、保存、切换。

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)
![Pillow](https://img.shields.io/badge/Image-Pillow-yellow)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D4?logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

![主界面](docs/screenshots/main.png)

## ✨ 特性

- 🎨 **5 套内置预设**：霓虹光晕、极简黑白、像素复古、糖果软糖、冰蓝琉璃 —— 全部由程序在运行时绘制（17 个角色 × 32/48 双尺寸），无需外置素材。
- 🖼️ **任意图片变光标**：PNG / JPG / BMP / GIF / WebP / ICO 自动转换为 `.cur`，内置热点选择器 —— 12 倍像素网格画布 + 局部放大镜，单击 / 拖动 / 方向键微调，点击位置所见即所得。
- 🎬 **原生 `.cur` / `.ani` 直接可用**：ANI 动画光标在应用内逐帧播放预览。
- 🖱️ **17 个系统指针角色全覆盖**：正常选择、帮助选择、后台运行、忙碌、精确选择、文本选择、手写、不可用、四向调整大小、移动、候选、链接选择、位置选择、个人选择。
- ⚡ **单击方案即应用**：左侧列表一键切换；支持**保存为自定义方案**、删除方案、**恢复 Windows 默认**（精确回滚到首次应用前的原始状态）。
- 👀 **真实体验台**：右侧「试一试」区域用系统原生方式加载光标文件，鼠标悬停即可体验真实效果（包括 ANI 动画），与应用后完全一致。
- 🛡️ **安全无侵入**：只写当前用户注册表（HKCU），无需管理员权限；首次应用前自动备份；光标资源不可变、UUID 命名，修改热点生成新资产，避免 Windows 文件缓存问题。

## 🎨 内置预设一览

![内置预设](docs/screenshots/presets.png)

## 🚀 快速开始

环境要求：Windows 10 / 11，Python 3.10+（已在 3.12 验证）。

**一键启动**：双击 `start.bat` —— 会自动创建 `.venv`、安装依赖并启动应用。

**手动运行**：

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m mouse_it
```

依赖只有两个：`PySide6-Essentials` 和 `Pillow`。

## 📖 使用指南

| 想做的事 | 怎么做 |
| --- | --- |
| 换一套现成风格 | 左侧「内置预设」**单击**任意方案，立即应用到系统 |
| 换单个角色的光标 | 在中间卡片上点「更换…」，选 `.cur` / `.ani` 或任意图片 |
| 用图片做光标 | 选图片后会弹出**热点选择器**：在画布上单击 / 拖动十字定出点击生效点，可切换「适应 / 填充 / 拉伸」缩放方式 |
| 微调已有光标的热点 | 选中角色 → 右侧「编辑热点…」，只改热点字段、像素无损 |
| 攒成自己的方案 | 顶栏「保存为方案」，命名后出现在左侧「我的方案」，右键可删除 |
| 回到系统默认 | 顶栏「恢复默认」或左侧「Windows 默认」（已保存方案不受影响） |
| 看效果 / 试手感 | 右侧大图预览（可显示热点十字），下方「试一试」区域直接用鼠标悬停体验 |

快捷键：`Ctrl+Enter` 应用当前编辑的方案。

### 热点选择器

![热点选择器](docs/screenshots/hotspot.png)

## ⌨️ 命令行

```bat
python -m mouse_it --check              # 检查运行环境（只读）
python -m mouse_it --check --ui         # 附加离屏界面冒烟检查
python -m mouse_it --list-presets       # 列出内置预设
python -m mouse_it --generate-presets   # 只生成预设文件（不改注册表）
python -m mouse_it --apply-preset neon  # 直接应用某套预设
python -m mouse_it --restore-default    # 恢复 Windows 默认指针
```

## 🔧 工作原理

- **应用方案**：写入 `HKCU\Control Panel\Cursors` 的 17 个角色值 + `(默认)` + `Scheme Source`，并在 `HKCU\Control Panel\Cursors\Schemes` 注册命名方案（Windows 控制面板「鼠标属性 → 指针」中可见），最后调用 `SystemParametersInfoW(SPI_SETCURSORS)` 立即生效。极少数系统版本 SPI 失败时自动降级为会话级 `SetSystemCursor` 并给出提示。
- **CUR 文件**：手写 CUR 二进制格式（`ICONDIR type=2` + 32bpp BGRA DIB + AND 掩码），每个光标同时嵌入 32px 与 48px 两个尺寸，热点按 32 基准坐标缩放。
- **恢复默认**：优先还原首次应用前的注册表备份（若其本身是 Windows 默认状态），否则使用系统默认模板（`HKLM\...\Control Panel\Cursors\Default`）。

### 数据目录

所有数据保存在 `%APPDATA%\MouseIt\`：

```
cursors\presets\<预设>\*.cur     内置预设（首次运行生成，约 1.5 秒）
cursors\assets\*.cur|*.ani       导入 / 转换生成的光标（不可变）
schemes.json                     用户方案与已应用快照
backup\initial_cursors.json      首次应用前的注册表备份
logs\mouse_it.log                运行日志
```

## 🗂️ 项目结构

```
mouse_it/
  roles.py                 17 个指针角色的权威定义（注册表值名、中文名、默认热点）
  cursor/
    cur_format.py          CUR 写入 / 解析 / 热点修改
    image_convert.py       任意图片 → CUR、原生光标导入
    ani.py                 ANI（RIFF/ACON）解析，用于预览
    preview.py             统一预览模型
  core/
    scheme_string.py       17 槽位方案字符串解析
    registry.py            HKCU / HKLM 指针注册表读写
    winapi.py              SystemParametersInfo / LoadCursorFromFile 等
    store.py               schemes.json 与资产管理
    scheme_service.py      应用 / 保存 / 删除 / 恢复默认的业务编排
  presets/
    base.py                17 种形状绘制 + 5 种视觉风格
    builder.py             首次运行生成 85 个预设 CUR
  ui/
    main_window.py         主窗口
    widgets.py             棋盘格预览、角色卡片、试一试、Toast
    hotspot_dialog.py      热点选择器
    style.py               深色主题 QSS
tests/                     34 个单元测试
```

## 🧪 测试

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

覆盖内容：方案字符串 17 槽位解析、CUR 二进制格式（字节级断言 + Win32 `LoadCursorFromFileW` / `GetIconInfo` 热点回读校验）、85 个预设文件校验、图片转换各缩放方式、ANI 解析、存储与 GC、注册表只读检查等。**自动测试不会写入真实注册表。**

## ⚠️ 注意事项

- 在 Windows 设置 → 辅助功能 → 鼠标指针和触控 中修改指针大小 / 颜色会重置自定义方案，回到 MouseIt 重新应用即可。
- 仅作用于当前用户（HKCU）；登录界面、锁屏界面仍使用系统默认指针。
- 修改显示缩放 / 分辨率、部分 Windows 更新后指针可能被重置，重新应用即可。
- 第三方指针软件、游戏内光标可能自行覆盖系统指针。

## 📄 License

[MIT](LICENSE)
