import requests
import json
import base64
import re
import io
import os
import time
from typing import Optional
from PIL import Image
from schema import StoryboardResult

def encode_image_compressed(image_path: str, max_side: int = 512) -> str:
    try:
        with Image.open(image_path) as img:
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            w, h = img.size
            if max(w, h) > max_side:
                if w > h: new_w, new_h = max_side, int(h * max_side / w)
                else: new_w, new_h = int(w * max_side / h), max_side
                img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=80)
            return base64.b64encode(buffer.getvalue()).decode('utf-8')
    except Exception as e:
        raise Exception(f"图片压缩失败: {str(e)}")

class MultiModelClient:
    @staticmethod
    def _get_url(base_url: str, endpoint: str) -> str:
        base = base_url.strip().rstrip('/')
        path = endpoint.strip().lstrip('/')
        full_url = f"{base}/{path}"
        print(f"\n[DEBUG] 发送请求到: {full_url}")
        return full_url

    @staticmethod
    def _safe_post(url, json_data, headers, timeout=None):
        try:
            print(f"[DEBUG] 使用模型: {json_data.get('model')}")
            resp = requests.post(url, json=json_data, headers=headers, timeout=timeout)
            if resp.status_code != 200:
                error_snippet = resp.text[:1000].replace('\n', ' ')
                return f"ERROR_HTTP_{resp.status_code}: {error_snippet}"
            try: return resp.json()
            except: return f"ERROR_NOT_JSON: {resp.text[:500]}"
        except requests.exceptions.RequestException as e:
            return f"ERROR_CONN: {str(e)}"

    @staticmethod
    def call_llm(config, image_path, user_prompt, system_prompt):
        # 哥，这里统一用 config.api_base 和 config.api_key
        url = MultiModelClient._get_url(config.api_base, "chat/completions")
        
        prompt = f"用户创意需求：{user_prompt}\n请输出一份详细的 Markdown 格式分镜脚本。"
        content = [{"type": "text", "text": prompt}]
        
        if image_path and os.path.exists(image_path):
            base64_img = encode_image_compressed(image_path)
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}})
            
        payload = {
            "model": config.llm_model.strip(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content}
            ]
        }
        headers = {"Authorization": f"Bearer {config.api_key.strip()}", "Content-Type": "application/json"}
        res = MultiModelClient._safe_post(url, payload, headers)
        if isinstance(res, str) and res.startswith("ERROR"): raise Exception(res)
        return res['choices'][0]['message']['content']

    @staticmethod
    def call_nano(config, prompt, image_path):
        url = MultiModelClient._get_url(config.api_base, "images/generations")
        clean_prompt = re.sub(r'```markdown|```', '', prompt).strip()
        payload = {"model": config.nano_model.strip(), "prompt": clean_prompt, "n": 1, "size": "1024x1024", "response_format": "b64_json"}
        if image_path:
            payload["image"] = f"data:image/jpeg;base64,{encode_image_compressed(image_path, max_side=1024)}"
        headers = {"Authorization": f"Bearer {config.api_key.strip()}", "Content-Type": "application/json"}
        res = MultiModelClient._safe_post(url, payload, headers)
        if isinstance(res, str) and res.startswith("ERROR"): raise Exception(res)
        try:
            b64_data = res['data'][0]['b64_json']
            if ',' in b64_data: b64_data = b64_data.split(',')[1]
            return base64.b64decode(b64_data)
        except Exception as e: raise Exception(f"解析图片数据失败: {str(e)}")

    @staticmethod
    def call_sora(config, prompt, reference_image_path):
        # 哥，咱们全员回归 Sora2 官方格式通道！画质就是生命线。
        # 针对连接被切断的问题，咱们增加请求头加固和超时控制
        url = f"{config.api_base.strip().rstrip('/')}/videos"
        model_name = config.sora_model.strip()
        ratio = config.video_aspect_ratio
        
        # 1. 严格按照官方文档分配规格
        if "pro" in model_name.lower():
            target_size = "1792x1024" if ratio == "16:9" else "1024x1792"
        else:
            target_size = "1280x720" if ratio == "16:9" else "720x1280"
            
        # 2. 封装数据
        api_watermark = "false" if config.video_watermark else "true"
        data = {
            "model": model_name,
            "prompt": prompt,
            "size": target_size,
            "seconds": str(config.video_duration),
            "watermark": api_watermark
        }
        
        # 哥，重点在这里：加固 Headers，模拟更真实的环境
        headers = {
            "Authorization": f"Bearer {config.api_key.strip()}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Connection": "close" # 哥，有时候断开连接重连比 keep-alive 更稳
        }
        
        print(f"\n[DEBUG] 正在请求官方通道: {url} | 模型: {model_name}")
        
        f = None
        try:
            files = None
            if reference_image_path and os.path.exists(reference_image_path):
                f = open(reference_image_path, "rb")
                files = {"input_reference": ("reference.jpg", f, "image/jpeg")}
            
            # 哥，咱们给它加个重试机制，万一网络闪断呢
            for attempt in range(3):
                try:
                    if files:
                        # multipart/form-data
                        resp = requests.post(url, data=data, files=files, headers=headers, timeout=60)
                    else:
                        # 哥，有些坑爹后端就算不传图也强制要求 multipart/form-data 格式
                        # 咱们通过传一个空的 files 字典，强行触发 requests 的 multipart 模式
                        resp = requests.post(url, data=data, files={"_type": (None, "text_only")}, headers=headers, timeout=60)
                    
                    if resp.status_code == 200:
                        res = resp.json()
                        return res.get("id") or str(res)
                    else:
                        # 如果是 4xx 或 5xx，直接抛出，不重试了（除非是 503/504）
                        if resp.status_code in [503, 504]:
                            time.sleep(2)
                            continue
                        raise Exception(f"接口报错({resp.status_code}): {resp.text[:500]}")
                except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                    if attempt < 2:
                        print(f"[DEBUG] 连接异常，正在进行第 {attempt+1} 次重试...")
                        time.sleep(2)
                        if f: f.seek(0) # 文件指针复位
                        continue
                    raise e
            
        except Exception as e: 
            raise Exception(f"Sora2 官方通道异常: {str(e)}")
        finally:
            if f: f.close()

    @staticmethod
    def query_sora_status(config, task_id):
        # 哥，咱们回归“第一性原理”：不管它结构怎么变，咱们只认结果。
        base_api = config.api_base.replace("/v1", "").strip().rstrip("/")
        url_v2 = f"{base_api}/v2/videos/generations/{task_id}"
        url_v1 = f"{config.api_base.strip().rstrip('/')}/videos/{task_id}"
        
        headers = {"Authorization": f"Bearer {config.api_key.strip()}"}
        
        def find_url_in_obj(obj):
            """哥，这是一个‘掘地三尺’的递归搜索，只要是 http 且带 mp4 的，统统拿来"""
            if isinstance(obj, str) and obj.startswith("http") and ".mp4" in obj.lower():
                return obj
            if isinstance(obj, dict):
                for v in obj.values():
                    found = find_url_in_obj(v)
                    if found: return found
            if isinstance(obj, list):
                for item in obj:
                    found = find_url_in_obj(item)
                    if found: return found
            return None

        try:
            # 哥，咱们先试 V2，不行闪击 V1
            resp = requests.get(url_v2, headers=headers, timeout=15)
            if resp.status_code != 200:
                resp = requests.get(url_v1, headers=headers, timeout=15)
            
            if resp.status_code != 200:
                return {"status": "error", "error": f"HTTP {resp.status_code}"}
            
            res = resp.json()
            print(f"\n[DEBUG] 任务 {task_id} 原始响应: {json.dumps(res)}")
            
            # 1. 暴力搜索视频地址
            video_url = find_url_in_obj(res)
            
            # 2. 状态逻辑：只要有地址，管它状态叫啥，统统算完成！
            raw_status = str(res.get("status", "unknown")).upper()
            is_success_status = raw_status in ["SUCCESS", "SUCCEEDED", "COMPLETED"]
            
            if video_url:
                final_status = "completed"
            elif is_success_status:
                # 状态说成功了但还没地址，说明 CDN 还在同步，咱们继续 processing
                final_status = "processing"
            else:
                status_map = {"FAILURE": "failed", "FAILED": "failed", "IN_PROGRESS": "processing", "NOT_START": "pending"}
                final_status = status_map.get(raw_status, raw_status.lower())

            return {
                "status": final_status,
                "progress": str(res.get("progress", "0")).replace("%", ""),
                "video_url": video_url,
                "error": res.get("fail_reason") or res.get("error")
            }
        except Exception as e: 
            return {"status": "error", "error": str(e)}
