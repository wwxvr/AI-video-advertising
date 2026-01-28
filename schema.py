from pydantic import BaseModel, Field
from typing import List, Optional

class Shot(BaseModel):
    id: int
    description: str
    shot_type: str
    narration: Optional[str] = ""
    image_path: Optional[str] = None # 生成的分镜图路径

class StoryboardResult(BaseModel):
    title: str
    theme: str
    shots: List[Shot]
    grid_prompt: str = Field(..., description="给 Nano-Banana 的指令")
    video_prompt: str = Field(..., description="给 Sora2 的指令")

class AppConfig(BaseModel):
    api_key: str = ""
    api_base: str = "https://api.bltcy.ai/v1"
    
    llm_model: str = "gemini-3-pro-preview"
    nano_model: str = "nano-banana-2"
    sora_model: str = "sora-2"
    
    # 哥，这里是通用视频参数，拒绝为特定模型“开后门”
    video_aspect_ratio: str = "9:16"
    video_duration: str = "10"
    video_total_duration: int = 15  # 总预估时长，默认15秒
    video_hd: bool = True
    video_watermark: bool = True
    video_audio: bool = True
    
    # 参考图
    reference_images: List[str] = [] # 多图参考列表
    
    # 预设库
    llm_presets: str = "gemini-3-pro-preview,gpt-4o,claude-3-5-sonnet,deepseek-chat,deepseek-reasoner"
    nano_presets: str = "nano-banana-2,flux-1-schnell,flux-1-dev"
    sora_presets: str = "sora-2,luma-video,kling-v1,wan2.5-t2v-preview,veo3.1"
    
    video_templates: str = "电影感: Cinematic, high dynamic range, 4k, slow motion\n赛博朋克: Cyberpunk style, neon lights\n极简工业: Minimalist, studio lighting, product focus"
    system_prompt: str = ""
    selected_prompt_file: str = "" # 哥，记录选中的模版文件名
