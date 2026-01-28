# 🚀 GitHub 发布指南

## ✅ 发布前检查清单

- [x] ✅ 代码已清理（无敏感信息）
- [x] ✅ `.gitignore` 已配置
- [x] ✅ `README.md` 已完善
- [x] ✅ `config.json.example` 已创建
- [x] ✅ 所有文件已添加到 Git

## 📋 发布步骤

### 第一步：配置 Git 身份（如果还没配置）

在 PowerShell 中执行：

```powershell
git config --global user.name "你的GitHub用户名"
git config --global user.email "你的GitHub邮箱"
```

### 第二步：创建首次提交

```powershell
cd "c:\Users\Administrator\Desktop\AI项目\ggp"
git commit -m "feat: 🎬 初始发布 - AI视频分镜工厂"
```

### 第三步：在 GitHub 创建仓库

1. 访问 https://github.com/new
2. **Repository name**: `ai-video-storyboard` (或你喜欢的名字)
3. **Description**: `基于AI的专业级视频分镜脚本与视觉预览工具`
4. **Public** / Private: 选择 Public（推荐开源）
5. **⚠️ 重要**: **不要**勾选以下选项：
   - ❌ Add a README file
   - ❌ Add .gitignore
   - ❌ Choose a license
6. 点击 **Create repository**

### 第四步：连接并推送代码

创建仓库后，GitHub 会显示命令。在项目目录执行：

```powershell
cd "c:\Users\Administrator\Desktop\AI项目\ggp"

# 添加远程仓库（替换为你的仓库URL）
git remote add origin https://github.com/你的用户名/ai-video-storyboard.git

# 重命名分支为 main
git branch -M main

# 推送代码
git push -u origin main
```

### 第五步：认证（如果需要）

如果提示输入用户名和密码：

1. **用户名**: 输入你的 GitHub 用户名
2. **密码**: **不要输入密码**，而是使用 **Personal Access Token**

#### 如何创建 Personal Access Token：

1. 访问：https://github.com/settings/tokens
2. 点击 **Generate new token** → **Generate new token (classic)**
3. **Note**: 填写 `ai-video-storyboard-push`
4. **Expiration**: 选择合适的时间（建议 90 天）
5. **Select scopes**: 勾选 `repo`（完整仓库权限）
6. 点击 **Generate token**
7. **复制生成的 token**（只显示一次！）

推送时，密码处粘贴这个 token。

## 🎉 完成！

发布成功后，访问你的仓库：
```
https://github.com/你的用户名/ai-video-storyboard
```

## 📝 后续更新

每次修改后：

```powershell
cd "c:\Users\Administrator\Desktop\AI项目\ggp"
git add .
git commit -m "描述你的修改"
git push
```

---

**提示**: 如果遇到问题，检查：
- Git 是否已安装：`git --version`
- 是否已配置用户信息：`git config --list`
- 网络连接是否正常
