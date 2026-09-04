# AI Study Assistant - Windows Demo

## 功能概述

一个挂后台的 AI 学习助手，任意场景可用（网课、PDF、文档等）。

### 核心交互

1. `Ctrl+Shift+A` - 呼出悬浮菜单
2. 点击悬浮球 - 进入截图+白板模式
3. `Ctrl+Shift+D` - 进入画板模式（圈注问题区域）
4. 鼠标拖动 - 画红色圆圈标注疑问点
5. 右侧对话框输入问题 - AI 根据截图+标注回答
6. `Escape` - 退出

### 使用前配置

推荐通过环境变量配置，避免把密钥写进源码 / 提交到 Git：

```bash
export AISA_API_KEY="your-api-key-here"                                  # 你的 API Key
export AISA_API_ENDPOINT="https://openrouter.ai/api/v1/chat/completions" # 可选，默认 OpenRouter
export AISA_MODEL="anthropic/claude-3.5-sonnet"                          # 可选，需支持多模态
```

（也可以直接编辑 `main.py` 顶部配置区的默认值，但不建议提交含密钥的改动。）

推荐使用 OpenRouter，支持多家模型统一接口。

## 快速开始

### 方式一：直接运行源码

Windows：

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Linux（开发 / 无头环境）：

```bash
# 需要 Qt/X11 运行库（Ubuntu 24.04 示例）
sudo apt-get install -y python3-venv libgl1 libegl1 libxkbcommon-x11-0 \
  libxcb-xinerama0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-cursor0

python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# GUI 需要一个 X 显示（例如 :1）
DISPLAY=:1 ./venv/bin/python main.py
```

> 说明：全局快捷键依赖 `keyboard`，在 Linux 上需要 root 且需真实输入设备。
> 无法注册时程序会自动降级，仅保留悬浮球点击方式，其余截图 / 标注 / 问答功能不受影响。

### 方式二：打包成 exe

双击运行 `build.bat`，会在 `dist\` 目录下生成 `AIStudyAssistant.exe`。

## 项目结构

```
ai-study-assistant/
├── main.py              # 主程序
├── requirements.txt     # 依赖列表
├── build.bat            # 打包脚本
└── README.md            # 说明文档
```

## 技术栈

- **PyQt5** - 透明悬浮层 + 画板 + 对话框
- **mss** - 跨平台截图
- **keyboard** - 全局快捷键
- **requests** - API 调用
- **OpenRouter** - 多模型统一接口

## 后续规划

- [ ] 记忆系统（多轮对话上下文压缩）
- [ ] 语音输入
- [ ] 配置面板（API key 可在界面设置）
- [ ] Android 版本
