# 本地题目内容编辑器

> 面向 **E听说（E听说中学）** 的本地题目内容编辑工具：带 HTML 编辑器、示范音频试听、两级分类、自动备份与原文记忆。纯本地运行，不联网、不含任何防火墙或网络拦截功能。

![license](https://img.shields.io/badge/license-MIT-blue.svg)

![platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)

![python](https://img.shields.io/badge/python-3.8%2B-green.svg)

---

## 演示视频点击图片查看
[![视频演示](https://github.com/user-attachments/assets/050ca324-f317-4ab3-9594-b49c6db6884a)](https://www.bilibili.com/video/BV1GAULzTE1k/?vd_source=51b4cf14094a73e42a6c3927bdf27996)

## 软件截图

<img width="1248" height="838" alt="image" src="https://github.com/user-attachments/assets/74485519-9af4-4377-94a6-d787cee66545" />

<img width="780" height="298" alt="image" src="https://github.com/user-attachments/assets/d30e363c-4e56-4c22-9f34-02c7f3178b77" />

## 修改效果

<img width="1001" height="678" alt="image" src="https://github.com/user-attachments/assets/050ca324-f317-4ab3-9594-b49c6db6884a" />

## 12/26附加提示

骗不了系统的E听说更新了新的功能，点击单词音素分析就露馅了

<img width="1006" height="685" alt="图片" src="https://github.com/user-attachments/assets/80634ce9-644e-4e3b-b425-cde8296fb77a" />

<img width="1020" height="686" alt="图片" src="https://github.com/user-attachments/assets/e76c6c92-80b4-4e60-86c2-4230c07cd338" />



## ⚠️ 使用声明（务必先读）

本工具仅用于对 **E听说（E听说中学）本地已完成的作业 / 练习** 进行内容编辑，供个人学习、复盘与练习使用。

- **严禁**用于任何非法用途，包括但不限于：伪造成绩、绕过正式考试、作弊、侵犯他人著作权或违反原软件使用条款。
- **仅可**在您**已完成**的作业数据上使用，不得用于正在进行或正式的测评。
- 本工具会在每次修改前**自动备份**原始文件，并**记住原文**，您可随时一键还原。
- 使用本工具产生的一切后果由使用者自行承担，作者不承担任何责任。
- 这个改了不会修改服务器所以你必须读出原来的答案才可以

MIT 许可证授予的是**软件代码**的使用权，不免除上述场景合规义务。两者并不冲突：许可证管代码，本声明管使用场景。

---

## 功能特性

| 功能           | 说明                                                              |
| ------------ | --------------------------------------------------------------- |
| **合规声明**     | 启动强制弹出，须勾选"仅用于已完成的作业"方可进入；顶部常驻合规横幅                              |
| **两级分类**     | 大分类 = 作业（按套题分组 + 下拉筛选）；小分类 = 题型（模仿朗读 / 信息转述 / 询问信息 / 听选信息），自动识别 |
| **HTML 编辑器** | 选中题目直接编辑显示文本，带实时预览窗口                                            |
| **音频试听**     | 内置播放器，可播放示范音频，支持拖动进度条                                           |
| **音频替换**     | 选择本地 mp3 / wav 替换示范音频                                           |
| **自动备份**     | 每次修改 / 替换 / 还原前，自动复制整份题目目录                                      |
| **记忆功能**     | 首次接触题目即保存原文快照（文本 + 音频），并记录每次操作历史                                |
| **一键还原**     | 还原到最初原文，或从任意历史备份还原                                              |
| **开箱通用**     | 自动定位当前用户的题目数据目录；端口占用自动顺延；数据目录不可写时自动回退                           |

---

## 快速开始

### 方式一：exe 版（推荐，无需 Python）

1. 下载 / 克隆本仓库，或到发布页下载单文件 exe。
2. 双击 **`题目内容编辑器.exe`**（单个文件，无需 Python、无需依赖目录）。
3. 浏览器会自动打开 `http://127.0.0.1:8765/`（端口被占用时自动顺延）。
4. 阅读并勾选同意声明 → 点 **检测目录…** → 选择一个存在的题目数据目录 → **扫描题目**。
5. 关闭那个黑色命令行窗口即停止服务。

> exe 是**单文件**，所有依赖已内嵌，可单独拷贝到任意目录运行；首次运行会在 exe 旁生成 `data/` 存放备份与记忆。随附 `LICENSE`。

### 方式二：源码运行

需要 Python 3.8+（当前版本全部使用标准库，无需第三方库）。

```bash
# Windows
双击 启动.bat

# 或命令行
python editor_server.py
```

- `启动.bat` 会自动尝试 `python` / `py -3` / `python3`，并**自动检测 `requirements.txt` 中的依赖、缺失时自动安装**（已安装会跳过）。打开即用，无需手动 pip install。
- 启动后浏览器打开 `http://127.0.0.1:8765/`。

### 重新打包 exe

双击 `打包exe.bat` 即可——脚本会**自动检测并安装 PyInstaller**（缺失时才装），无需手动 pip install。

打包脚本使用 `--onefile` 生成**单文件 exe**，输出到源码目录之外的 `../E听说题目编辑器/`，源码完整保留、不会被删除。

---

## 目录结构

```
题目编辑器/                       ← 源码目录
├── LICENSE                 MIT 许可证
├── README.md               本文件
├── editor_server.py        后端服务 + HTTP API（源码）
├── web/
│   └── index.html          前端界面（源码）
├── 启动.bat                源码运行入口
├── 打包exe.bat             重新打包单文件 exe
└── data/                   源码运行时的数据（备份 / 记忆 / 配置）

E听说题目编辑器/                ← 发布目录（与源码目录平级，独立）
├── 题目内容编辑器.exe        单文件 exe（依赖已内嵌，无需 Python）
├── LICENSE                 MIT 许可证
├── README.md               本文件
└── data/                   exe 运行时生成的数据（备份 / 记忆 / 配置）
```

---

## 它识别什么数据

程序扫描一个"数据根目录"，其结构为：

```
<数据根目录>/
├── <作业ID>/                  例如 469646（视为大分类）
│   ├── content_XXX/           每道小题
│   │   ├── content.json       显示文本在 info.value
│   │   ├── content2.json
│   │   ├── info.json
│   │   └── material/
│   │       └── content.mp3    示范音频
│   └── template_XXX/
└── ...
```

- **大分类**：以作业 ID 为单位，内置常见作业名称映射，未收录的显示为"作业 <ID>"。
- **小分类**：根据 `content.json` 的 `structure_type` 推断：
  - `collector.read` → 模仿朗读
  - `collector.picture` → 听选信息
  - `collector.role` → 信息转述 / 询问信息（按文本内容细分）

程序不会修改上述结构以外的文件，也不联网。

---

## 隐私与安全

- 服务只监听 **127.0.0.1（本地回环）**，不对外暴露端口。
- 不含任何联网、上传、防火墙或网络拦截代码。
- 所有备份、记忆、配置均保存在本地 `data/` 目录，不上传。
- 请自行保管好备份数据，其中包含原文文本与音频副本。

---

## 许可证

[MIT](LICENSE) 
