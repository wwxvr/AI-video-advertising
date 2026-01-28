# 🎬 AI 视频分镜工厂

> 基于 AI 的专业级视频分镜脚本与视觉预览工具

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

本项目旨在通过 AI 技术简化影视广告、短视频的创作流程，从创意描述到多格分镜预览，再到最终视频生成，实现一站式自动化。

---

## ✨ 核心功能

- **🤖 AI 分镜脚本生成**：基于 LLM 深度理解创意意图，自动拆解镜头语言
- **📐 9格预览生成**：遵循行业标准的 3x3 分镜网格展示
- **🎨 多模型驱动**：支持 Gemini、GPT-4o、Claude 等多种主流模型
- **🎥 多段视频合成**：支持从分镜直接生成连续的预览视频
- **🖥️ GUI 交互界面**：为非技术创作者提供直观的操作体验
- **📝 提示词模板库**：内置多种专业导演提示词模板

## 🛠️ 技术栈

- **Python 3.11+**：现代 Python 特性支持
- **Tkinter**：原生 GUI 框架
- **Pydantic**：数据验证与配置管理
- **OpenAI API**：多模型统一接口
- **Pillow**：图像处理

## 📦 快速开始

### 环境要求

- Python 3.11 或更高版本
- Git（用于克隆仓库）

### 安装步骤

1. **克隆仓库**
   ```bash
   git clone https://github.com/你的用户名/ai-video-storyboard.git
   cd ai-video-storyboard
   ```

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **配置 API 密钥**
   ```bash
   # 复制配置模板
   cp config.json.example config.json
   
   # 编辑 config.json，填入你的 API 密钥
   # 注意：config.json 已在 .gitignore 中，不会被提交到仓库
   ```

## 🚀 使用方法

### GUI 模式（推荐）

运行图形界面程序：

```bash
python gui.py
```

界面功能：
- 📤 上传参考图片
- ✍️ 输入创意描述
- 🎯 选择模型和参数
- 🎬 一键生成分镜脚本和预览

### 命令行模式

```bash
python main.py --image path/to/reference.jpg --prompt "你的创意描述" --model gemini-3-pro-preview
```

参数说明：
- `--image`: 参考图片路径（必需）
- `--prompt`: 创意描述（可选，默认："生成一个充满未来科技感的广告分镜"）
- `--model`: 使用的 LLM 模型（可选，默认："gemini-1.5-pro"）
- `--base_url`: API Base URL（可选）

## 📁 项目结构

```
.
├── gui.py              # GUI 主程序
├── main.py             # 命令行入口
├── generator.py        # AI 生成核心逻辑
├── schema.py           # 数据模型定义
├── build_exe.py        # 打包脚本
├── config.json.example # 配置模板
├── requirements.txt    # 依赖清单
├── prompts/            # 提示词模板库
│   ├── 9格广告.txt
│   └── 默认万能导演.txt
└── README.md           # 项目说明
```

## ⚙️ 配置说明

### config.json 配置项

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `api_key` | API 密钥（必需） | - |
| `api_base` | API 基础 URL | `https://api.bltcy.ai/v1` |
| `llm_model` | LLM 模型名称 | `gemini-3-pro-preview` |
| `nano_model` | 图像生成模型 | `nano-banana-2` |
| `sora_model` | 视频生成模型 | `sora-2` |
| `video_aspect_ratio` | 视频宽高比 | `16:9` |
| `video_duration` | 单段视频时长（秒） | `15` |

### 提示词模板

在 `prompts/` 目录下可以添加自定义提示词模板，支持：
- 9格广告分镜
- 动漫风格分镜
- 专业广告分镜
- 自定义模板

## 🔧 开发

### 打包为可执行文件

```bash
python build_exe.py
```

生成的可执行文件位于 `dist/` 目录。

## 📝 许可证

本项目采用 [MIT License](LICENSE) 开源协议。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

---

**Made with ❤️ for creators**
