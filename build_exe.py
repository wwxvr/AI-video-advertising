import PyInstaller.__main__
import os
import shutil

# 1. 定义名称
english_name = "AI_Video_Factory"
chinese_name = "AI视频分镜工厂"

# 2. 清理旧文件
for path in ['build', 'dist', f"{english_name}.spec", f"{chinese_name}.spec"]:
    if os.path.exists(path):
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)

# 3. 用英文名执行打包 (确保过程不乱码)
print(f"正在打包 {english_name}...")
PyInstaller.__main__.run([
    'gui.py',
    '--noconsole',
    '--onefile',
    '--clean',
    '--name', english_name
])

# 4. 打包完成后，在文件系统层面重命名
old_path = os.path.join("dist", f"{english_name}.exe")
new_path = os.path.join("dist", f"{chinese_name}.exe")

if os.path.exists(old_path):
    if os.path.exists(new_path):
        os.remove(new_path)
    os.rename(old_path, new_path)
    print(f"\n成功！文件名已强制更正为: {new_path}")
else:
    print("\n打包失败，未找到生成的 EXE 文件。")
