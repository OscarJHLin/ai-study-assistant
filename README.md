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

编辑 `main.py`，填入你的 API 配置：

```python
API_KEY = "your-api-key-here"          # 填入你的 API Key
API_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "anthropic/claude-3.5-sonnet"  # 或其他支持多模态的模型
```

推荐使用 OpenRouter，支持多家模型统一接口。

## 快速开始

### 方式一：直接运行源码

```bash
# 创建虚拟环境
python -m venv venv
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 运行
python main.py
```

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
