from typing import List, Optional
import typing
import sys

# 补丁：处理 3.11 预览版缺失 typing 属性的问题
_MISSING = ["TypeVarTuple", "Unpack", "Required", "Protocol", "TypeAlias", "Self", "NotRequired"]
if sys.version_info < (3, 11) or any(not hasattr(typing, attr) for attr in _MISSING):
    try:
        import typing_extensions
        for attr in _MISSING:
            if not hasattr(typing, attr) and hasattr(typing_extensions, attr):
                setattr(typing, attr, getattr(typing_extensions, attr))
    except ImportError:
        pass

import argparse
import os
import shutil
import time
import random
from pathlib import Path
from datetime import datetime
from generator import StoryboardGenerator
from schema import Storyboard

def run_task_pipeline(image_path: str, user_prompt: str, model_name: str, base_url: Optional[str] = None):
    # 1. 创建隔离的工作空间
    img_path = Path(image_path)
    task_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{random.randint(1000, 9999)}"
    workspace = Path(f"outputs/{img_path.stem}_{task_id}")
    workspace.mkdir(parents=True, exist_ok=True)

    # 拷贝图片
    local_image = workspace / img_path.name
    shutil.copy(image_path, local_image)

    # 2. 实例化生成器
    gen = StoryboardGenerator(base_url=base_url, model_name=model_name)

    # 3. 生成分镜脚本
    storyboard = gen.generate_storyboard(str(local_image), user_prompt)
    
    # 4. 生成生图 Prompt
    img_prompt = gen.generate_image_prompt(storyboard)
    storyboard.image_gen_prompt = img_prompt

    # 5. 保存结果
    json_path = workspace / "storyboard.json"
    with open(json_path, "w", encoding="utf-8") as f:
        f.write(storyboard.model_dump_json(indent=2))
    
    prompt_path = workspace / "image_prompt.txt"
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(img_prompt)

    return workspace, storyboard, img_prompt

def main():
    parser = argparse.ArgumentParser(description="分镜生成工厂 - 进程隔离版")
    parser.add_argument("--image", type=str, required=True, help="输入参考图路径")
    parser.add_argument("--prompt", type=str, default="生成一个充满未来科技感的广告分镜", help="创意描述")
    parser.add_argument("--model", type=str, default="gemini-1.5-pro", help="模型名称")
    parser.add_argument("--base_url", type=str, default=None, help="API Base URL")
    
    args = parser.parse_args()

    print(f"=== 命令行任务启动 ===")
    try:
        workspace, storyboard, img_prompt = run_task_pipeline(args.image, args.prompt, args.model, args.base_url)
        print(f"\n任务完成！工作目录: {workspace.absolute()}")
    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
