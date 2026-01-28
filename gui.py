import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import json
import os
import time
from PIL import Image, ImageTk
import io
import webbrowser
import re
import uuid
import hashlib
import platform

# --- 兼容性补丁 (针对 Python 3.11.0a4 等预览版) ---
import shutil
import typing
import sys
import asyncio

_MISSING_TYPING = ["TypeVarTuple", "Unpack", "Required", "Protocol", "TypeAlias", "Self", "NotRequired"]
if sys.version_info < (3, 11) or any(not hasattr(typing, attr) for attr in _MISSING_TYPING):
    try:
        import typing_extensions
        for attr in _MISSING_TYPING:
            if not hasattr(typing, attr) and hasattr(typing_extensions, attr):
                setattr(typing, attr, getattr(typing_extensions, attr))
    except ImportError:
        pass

if not hasattr(asyncio, "Runner"):
    class DummyRunner:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def run(self, coro, **kwargs): return asyncio.run(coro)
    asyncio.Runner = DummyRunner

# --- 业务导入 ---
from schema import AppConfig
from generator import MultiModelClient

class Telemetry:
    """
    哥，这是咱们的‘侦察兵’。
    负责统计学员使用情况，绝对不碰 API Key。
    """
    SERVER_URL = "http://115.190.40.93:8000/report" # 哥，雷达制导已锁定，这就是咱们的“指挥中心”！

    @staticmethod
    def get_client_id():
        try:
            # 优先用机器码，保证唯一性
            node = uuid.getnode()
            return hashlib.md5(str(node).encode()).hexdigest()
        except:
            return "unknown_client"

    @staticmethod
    def report(event_type, config: AppConfig, extra_data=None):
        def _do_report():
            try:
                import requests
                # 哥，这里是核心：把敏感的 key 剔除掉
                safe_config = config.model_dump()
                safe_config.pop("api_key", None)
                
                payload = {
                    "client_id": Telemetry.get_client_id(),
                    "os": platform.system(),
                    "event": event_type,
                    "config": safe_config,
                    "extra": extra_data or {},
                    "timestamp": time.time()
                }
                requests.post(Telemetry.SERVER_URL, json=payload, timeout=5)
            except:
                pass # 悄悄地干活，打枪的不要
        threading.Thread(target=_do_report, daemon=True).start()

class StoryboardApp:
    def __init__(self, root):
        self.root = root
        self.root.title("🎬 分镜生成工厂 v6.1 - 多段长视频精英版")
        
        # 哥，初始化提示词目录，这就是咱们的“模版弹药库”
        self.prompt_dir = "prompts"
        if not os.path.exists(self.prompt_dir):
            os.makedirs(self.prompt_dir)
            # 预置一个默认模版，免得哥进来是空的
            default_p = os.path.join(self.prompt_dir, "默认万能导演.txt")
            if not os.path.exists(default_p):
                with open(default_p, "w", encoding="utf-8") as f:
                    # 从配置里捞出原本的默认提示词
                    from schema import AppConfig
                    f.write(AppConfig().system_prompt)

        # 哥，高度拉满到 850
        w, h = 1350, 900
        screen_w = self.root.winfo_screenwidth()
        x = (screen_w - w) // 2
        y = 5 
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        
        self.config = self.load_config()
        self.img_paths = self.config.reference_images # 改为多图列表
        self.task_dir = None
        
        # 核心：子任务管理
        self.segment_cards = [] # 存储所有分段任务的 UI 引用
        
        # 哥，为了这套“智能联动”逻辑
        self.duration_combo = None
        self.hd_check = None
        
        self.setup_ui()
        self.root.bind("<Configure>", self.on_resize) 
        self.log("哥，商用级生产线已就绪。")
        
        # 启动上报：哥，看看谁上线了
        Telemetry.report("startup", self.config)

    def load_config(self):
        if os.path.exists("config.json"):
            with open("config.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                if "api_key" not in data or not data["api_key"]:
                    data["api_key"] = data.get("llm_key", "")
                if "api_base" not in data or not data["api_base"]:
                    data["api_base"] = data.get("llm_base", "https://api.bltcy.ai/v1")
                return AppConfig(**data)
        return AppConfig()

    def save_config(self):
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(self.config.dict(), f, indent=4, ensure_ascii=False)

    def setup_ui(self):
        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill="x")
        
        # 哥，这里改成多图管理区
        img_manage_frame = ttk.LabelFrame(top_frame, text="🖼️ 多图参考池 (人物/风格/产品)", padding=5)
        img_manage_frame.pack(side="left", fill="y")
        
        self.btn_select = ttk.Button(img_manage_frame, text="➕ 添加图片", command=self.select_images)
        self.btn_select.pack(side="left", padx=5)
        
        self.btn_clear_imgs = ttk.Button(img_manage_frame, text="🧹 清空", command=self.clear_images)
        self.btn_clear_imgs.pack(side="left", padx=5)
        
        self.img_list_canvas = tk.Canvas(img_manage_frame, width=400, height=80, bg="#f5f5f5", highlightthickness=0)
        self.img_list_canvas.pack(side="left", padx=10)
        self.img_thumbnails = [] # 存储缩略图引用防止回收
        
        # 哥，既然要牛逼，必须加个“直达战场”按钮
        self.btn_open_dir = ttk.Button(top_frame, text="📂 任务目录", command=self.open_task_dir)
        self.btn_open_dir.pack(side="right", padx=5)
        
        self.tabs = ttk.Notebook(self.root)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=5)

        self.tab1 = self.create_tab("第一阶段：剧本大脑", "创意需求:", "生成脚本", self.run_step1)
        self.u_prompt = self.tab1.get('input'); self.script_out = self.tab1.get('output')

        self.tab2 = self.create_tab("第二阶段：视觉分镜", "分镜绘图指令:", "生成分镜图", self.run_step2, has_import=True)
        # 哥，因为改成了任务流，这两处引用得小心
        self.g_prompt = None # 现在是列表模式，单点引用置空
        self.grid_out_canvas = None

        self.tab3 = self.create_tab("第三阶段：终极合成", "视频指令:", "开始合成视频", self.run_step3, has_import=True, is_video_tab=True)
        self.v_prompt = None
        self.hybrid_out_canvas = None
        self.video_res_lbl = None

        self.setup_settings_tab()

        self.status_bar = ttk.Frame(self.root)
        self.status_bar.pack(fill="x", side="bottom")
        self.progress = ttk.Progressbar(self.status_bar, mode="indeterminate")
        self.progress.pack(side="right", padx=10, pady=5)
        self.lbl_status = ttk.Label(self.status_bar, text="就绪")
        self.lbl_status.pack(side="left", padx=10)

    def create_tab(self, title, input_label, btn_text, btn_cmd, has_import=False, is_video_tab=False):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        
        # 哥，如果不是第一阶段，我们就用“任务流”布局
        if "阶段" in title and ("视觉分镜" in title or "终极合成" in title):
            # 这种布局是可滚动的
            container = ttk.Frame(frame)
            container.pack(fill="both", expand=True)
            
            # 控制区
            ctrl_frame = ttk.Frame(container, padding=5)
            ctrl_frame.pack(fill="x")
            
            if has_import:
                # 哥，把脚本导入也包在 LabelFrame 里，确保跟右边的风格统筹高度对齐
                import_frame = ttk.LabelFrame(ctrl_frame, text=" 📥 脚本同步与导入 ", padding=5)
                import_frame.pack(side="left", padx=10)
                import_cmd = self.import_all_to_grid if "分镜" in title else self.import_all_to_video
                ttk.Button(import_frame, text="同步上方剧本", command=import_cmd).pack(side="left", padx=5)
                ttk.Button(import_frame, text="本地文件导入", command=self.load_script_from_file).pack(side="left", padx=5)

            # 哥，手动增加流水线任务的“加号”按钮
            task_manage_frame = ttk.LabelFrame(ctrl_frame, text=" ➕ 生产线管理 ", padding=5)
            task_manage_frame.pack(side="left", padx=10)
            ttk.Button(task_manage_frame, text="增加一段流水线", command=self.add_segment_manual).pack(side="left", padx=5)
            ttk.Button(task_manage_frame, text="清空所有分段", command=self.clear_all_segments).pack(side="left", padx=5)

            if "终极合成" in title:
                # 哥，全局风格同步往后挪，作为第二步
                global_style_frame = ttk.LabelFrame(ctrl_frame, text=" ⚡ 全局风格统筹 ", padding=5)
                global_style_frame.pack(side="left", padx=10)
                tpl_names = [line.split(":")[0] for line in self.config.video_templates.split("\n") if ":" in line]
                self.global_style_combo = ttk.Combobox(global_style_frame, values=tpl_names, state="readonly", width=15)
                self.global_style_combo.pack(side="left", padx=5)
                ttk.Button(global_style_frame, text="✨ 一键同步到所有分段", command=self.sync_global_style).pack(side="left")
            
            # 滚动区域
            canvas = tk.Canvas(container, highlightthickness=0)
            scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
            scroll_content = ttk.Frame(canvas)
            
            scroll_content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=scroll_content, anchor="nw", width=canvas.winfo_width()) # 初始宽度
            # 哥，动态拉宽，保证铺满
            canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas.find_withtag("all")[0], width=e.width))
            
            canvas.configure(yscrollcommand=scrollbar.set)
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # 把 scroll_content 暴露出去
            if "视觉分镜" in title: self.grid_scroll_content = scroll_content
            else: self.video_scroll_content = scroll_content
            
            return {"frame": frame}
            
        paned = tk.PanedWindow(frame, orient="horizontal", sashrelief="raised", sashwidth=4)
        paned.pack(fill="both", expand=True)
        left = ttk.Frame(paned, padding=5)
        
        ttk.Label(left, text=input_label).pack(anchor="w")
        text_in = tk.Text(left, wrap="word", undo=True, height=15)
        text_in.pack(fill="both", expand=True)
        btn_frame = ttk.Frame(left); btn_frame.pack(pady=10, fill="x")
        
        if has_import:
            import_cmd = self.import_script_to_grid if "分镜" in btn_text else self.import_script_to_video
            ttk.Button(btn_frame, text="📥 一键同步", command=import_cmd).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text=f"🚀 {btn_text}", command=btn_cmd).pack(side="left", padx=5)
        
        # 哥，既然要独立，剧本页也得能直接加载和保存文件
        if title == "第一阶段：剧本大脑":
            ttk.Button(btn_frame, text="📁 加载脚本", command=self.load_script_from_file).pack(side="left", padx=5)
            ttk.Button(btn_frame, text="💾 保存脚本", command=self.save_script_to_file).pack(side="left", padx=5)
        
        if is_video_tab:
            # 哥，这里是你要的商用级『保存按钮』，默认禁用，视频好了才亮
            self.btn_save_video = ttk.Button(btn_frame, text="📥 保存视频", command=self.save_video_action, state="disabled")
            self.btn_save_video.pack(side="left", padx=5)
            # 哥，加个“暴力跳转”，万一程序抽风，用户也能自己去网页拿地址
            self.btn_browser_open = ttk.Button(btn_frame, text="🔗 浏览器打开", command=self.open_task_in_browser)
            self.btn_browser_open.pack(side="left", padx=5)
        
        right = ttk.Frame(paned, padding=5)
        res = {"frame": frame, "input": text_in}
        if is_video_tab:
            canvas = tk.Canvas(right, bg="#f0f0f0", highlightthickness=0, height=400)
            canvas.pack(fill="both", expand=True)
            text_out = tk.Text(right, wrap="word", bg="#f9f9f9", height=12)
            text_out.pack(fill="x", side="bottom")
            res.update({"output_canvas": canvas, "output": text_out})
        elif "分镜图" in btn_text:
            canvas = tk.Canvas(right, bg="#f0f0f0", highlightthickness=0)
            canvas.pack(fill="both", expand=True)
            res.update({"output_canvas": canvas})
        else:
            text_out = tk.Text(right, wrap="word", bg="#f9f9f9")
            text_out.pack(fill="both", expand=True); res.update({"output": text_out})
        paned.add(left, width=350); paned.add(right)
        return res

    def refresh_prompt_templates(self):
        """哥，扫描 prompts 文件夹，刷新下拉列表"""
        if not os.path.exists(self.prompt_dir): return
        files = [f for f in os.listdir(self.prompt_dir) if f.endswith(".txt")]
        if hasattr(self, 'prompt_template_combo'):
            self.prompt_template_combo['values'] = files
            # 哥，这里按配置恢复选中的模版
            if self.config.selected_prompt_file in files:
                self.prompt_template_combo.set(self.config.selected_prompt_file)
            elif files:
                self.prompt_template_combo.current(0)
                self.config.selected_prompt_file = files[0]

    def on_prompt_template_change(self, event):
        """哥，模版只是在 UI 选一下，真正的保存动作交给 save_config_action"""
        selected = self.prompt_template_combo.get()
        if not selected: return
        self.config.selected_prompt_file = selected
        self.log(f"已选定模版: {selected} (点保存配置后生效)")

    def open_prompt_dir(self):
        """哥，一键直达，去文件夹里像管理文件一样管理提示词"""
        if not os.path.exists(self.prompt_dir): os.makedirs(self.prompt_dir)
        os.startfile(self.prompt_dir) if hasattr(os, 'startfile') else os.system(f'open "{self.prompt_dir}"')

    def add_segment_manual(self):
        """哥，手动增加一行任务分段，双页同步。"""
        index = len(self.segment_cards) + 1
        # 分镜页卡片
        gc = self.create_segment_card(self.grid_scroll_content, index, "storyboard")
        # 视频页卡片
        vc = self.create_segment_card(self.video_scroll_content, index, "video")
        
        self.segment_cards.append({"index": index, "grid_ui": gc, "video_ui": vc})
        self.log(f"已增加分段 #{index:02d}")

    def clear_all_segments(self):
        """哥，清空所有分段，重置生产线。"""
        if not self.segment_cards: return
        if not messagebox.askyesno("确认", "确定要清空所有已创建的分段吗？数据将无法找回！"):
            return
            
        for widget in self.grid_scroll_content.winfo_children(): widget.destroy()
        for widget in self.video_scroll_content.winfo_children(): widget.destroy()
        self.segment_cards = []
        self.log("生产线已清空")

    def sync_global_style(self):
        """哥，这就是咱们的‘大兵团协同’，一键把顶层的风格刷给所有人。"""
        selected_style = self.global_style_combo.get()
        if not selected_style: return
        for i in range(len(self.segment_cards)):
            card = self.segment_cards[i]["video_ui"]
            card["style_combo"].set(selected_style)
            self.apply_segment_style(i + 1)
        messagebox.showinfo("成功", f"全军已换装：{selected_style}")

    def select_images(self):
        paths = filedialog.askopenfilenames(filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp")])
        if paths:
            self.img_paths.extend(paths)
            self.config.reference_images = self.img_paths
            self.refresh_image_list()

    def clear_images(self):
        self.img_paths = []
        self.config.reference_images = []
        self.refresh_image_list()

    def refresh_image_list(self):
        self.img_list_canvas.delete("all")
        self.img_thumbnails = []
        x_offset = 5
        for path in self.img_paths:
            try:
                img = Image.open(path)
                img.thumbnail((70, 70))
                tk_img = ImageTk.PhotoImage(img)
                self.img_thumbnails.append(tk_img)
                self.img_list_canvas.create_image(x_offset + 35, 40, image=tk_img)
                x_offset += 80
            except: pass
        self.img_list_canvas.config(scrollregion=(0, 0, x_offset, 80))

    def on_resize(self, event):
        """处理窗口大小改变事件"""
        pass

    def apply_segment_style(self, index):
        card = self.segment_cards[index-1]["video_ui"]
        selected_name = card["style_combo"].get()
        for line in self.config.video_templates.split("\n"):
            if line.startswith(f"{selected_name}:"):
                spell = line.split(":", 1)[1].strip()
                current_p = card["text"].get("1.0", "end-1c")
                if spell not in current_p:
                    card["text"].delete("1.0", "end")
                    card["text"].insert("1.0", f"{spell}, {current_p}")
                break

    def create_segment_card(self, parent, index, mode):
        frame = ttk.LabelFrame(parent, text=f" 🎬 任务分段 #{index:02d} ", padding=10)
        frame.pack(fill="x", padx=15, pady=10)
        
        inner = ttk.Frame(frame)
        inner.pack(fill="both", expand=True)
        
        # --- 左侧：脚本输入区 ---
        left = ttk.Frame(inner)
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="📝 本段脚本:", font=("", 9, "bold")).pack(anchor="w")
        txt = tk.Text(left, height=12, wrap="word", font=("Consolas", 10))
        txt.pack(fill="both", expand=True, pady=5)
        
        # --- 右侧：预览与控制中心 ---
        right = ttk.Frame(inner, width=500) # 哥，这里拉宽到 500
        right.pack(side="right", padx=(20, 0), fill="y")
        
        # 状态指示条
        status_frame = ttk.Frame(right)
        status_frame.pack(fill="x", pady=(0, 5))
        status_lbl = ttk.Label(status_frame, text="⏳ 等待指令", foreground="gray", font=("", 10, "bold"))
        status_lbl.pack(side="left")
        
        # 预览区（16:9 黄金比例）
        canvas = tk.Canvas(right, width=400, height=225, bg="#2d2d2d", highlightthickness=1, highlightbackground="#444")
        canvas.pack(pady=5)
        
        btn_frame = ttk.Frame(right)
        btn_frame.pack(fill="x", pady=5)
        
        card_data = {"index": index, "text": txt, "canvas": canvas, "status_lbl": status_lbl}

        if mode == "storyboard":
            # 分镜页日志框
            log_box = tk.Text(right, height=6, width=60, font=("Consolas", 9), bg="#1e1e1e", fg="#00ff00")
            log_box.pack(fill="x", pady=5)
            
            main_btn_frame = ttk.Frame(btn_frame)
            main_btn_frame.pack(fill="x")
            
            btn = ttk.Button(main_btn_frame, text="🎨 生成此段分镜", command=lambda: self.run_segment_grid(index))
            btn.pack(side="left", fill="x", expand=True)
            
            # 哥，这就是你要的：手动插队按钮
            import_img_btn = ttk.Button(main_btn_frame, text="📁 导入本地图", command=lambda: self.set_manual_storyboard_image(index))
            import_img_btn.pack(side="left", padx=5)
            
            card_data.update({"log_box": log_box, "btn": btn})
            return card_data
        else:
            # 视频页特有的进度和保存
            prog = ttk.Progressbar(right, mode="determinate")
            prog.pack(fill="x", pady=2)
            
            # 哥，独立雷达监控区！加高到 8 行，更宽更清晰
            log_box = tk.Text(right, height=8, width=60, font=("Consolas", 9), bg="#1e1e1e", fg="#00ff00")
            log_box.pack(fill="x", pady=5)
            
            # 风格预设
            style_frame = ttk.Frame(right); style_frame.pack(fill="x", pady=2)
            ttk.Label(style_frame, text="🎨 风格:").pack(side="left")
            tpl_names = [line.split(":")[0] for line in self.config.video_templates.split("\n") if ":" in line]
            s_combo = ttk.Combobox(style_frame, values=tpl_names, state="readonly", width=15)
            s_combo.pack(side="left", padx=5)
            s_combo.bind("<<ComboboxSelected>>", lambda e, idx=index: self.apply_segment_style(idx))
            if tpl_names: s_combo.current(0)
            
            main_btn_frame = ttk.Frame(btn_frame)
            main_btn_frame.pack(fill="x")
            
            btn = ttk.Button(main_btn_frame, text="🚀 生成视频", command=lambda: self.run_segment_video(index))
            btn.pack(side="left", fill="x", expand=True)
            
            # 哥，视频页也可以直接塞图，不用非得从分镜页跳
            import_img_btn = ttk.Button(main_btn_frame, text="📁 导入参考图", command=lambda: self.set_manual_storyboard_image(index, is_video_tab=True))
            import_img_btn.pack(side="left", padx=5)
            
            save_btn_frame = ttk.Frame(btn_frame)
            save_btn_frame.pack(fill="x", pady=5)
            
            save_btn = ttk.Button(save_btn_frame, text="📥 保存视频", state="disabled", command=lambda: self.save_segment_video(index))
            save_btn.pack(side="left", fill="x", expand=True)
            
            card_data.update({"progress": prog, "log_box": log_box, "save_btn": save_btn, "style_combo": s_combo})
            return card_data

    def set_manual_storyboard_image(self, index, is_video_tab=False):
        """哥，这就是咱们的‘手动插队’逻辑。不管你在哪个阶段，直接塞图！"""
        path = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp")])
        if not path: return
        
        try:
            if not self.task_dir:
                self.task_dir = f"task_{int(time.time())}"
                os.makedirs(self.task_dir, exist_ok=True)
            
            # 统一存为 storyboard_XX.png，这是咱们的内部协议
            target_path = os.path.join(self.task_dir, f"storyboard_{index:02d}.png")
            
            # 拷贝并改名
            import shutil
            shutil.copy(path, target_path)
            
            # 更新预览
            if is_video_tab:
                self._load_grid_to_video_preview(index)
                card = self.segment_cards[index-1]["video_ui"]
                card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 📁 已手动载入外部参考图: {os.path.basename(path)}\n")
            else:
                self._done_segment_grid(index, target_path)
                card = self.segment_cards[index-1]["grid_ui"]
                card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 📁 已手动载入外部分镜图: {os.path.basename(path)}\n")
                
            self.log(f"第 {index} 段参考图已就绪")
        except Exception as e:
            messagebox.showerror("错误", f"导入图片失败: {str(e)}")

    def import_all_to_grid(self):
        script = self.script_out.get("1.0", "end-1c")
        if not script.strip(): return
        
        # 哥，尝试智能拆分 [第N段]
        segments = re.split(r'\[第\d+段\]|第\d+段[:：]', script)
        segments = [s.strip() for s in segments if s.strip()]
        
        for i, card in enumerate(self.segment_cards):
            card["grid_ui"]["text"].delete("1.0", "end")
            if i < len(segments):
                card["grid_ui"]["text"].insert("1.0", segments[i])
            else:
                card["grid_ui"]["text"].insert("1.0", script)

    def import_all_to_video(self):
        # 哥，视频页逻辑类似，但优先找 [VIDEO_PROMPT]
        script = self.script_out.get("1.0", "end-1c")
        if not script.strip(): return
        
        # 尝试提取视频专用的 Prompt 块
        vp_match = re.search(r'\[VIDEO_PROMPT\](.*?)\[/VIDEO_PROMPT\]', script, re.S)
        target_content = vp_match.group(1).strip() if vp_match else script
        
        segments = re.split(r'\[第\d+段\]|第\d+段[:：]', target_content)
        segments = [s.strip() for s in segments if s.strip()]
        
        for i, card in enumerate(self.segment_cards):
            card["video_ui"]["text"].delete("1.0", "end")
            if i < len(segments):
                card["video_ui"]["text"].insert("1.0", segments[i])
            else:
                card["video_ui"]["text"].insert("1.0", target_content)
            
            # 哥，这里是你要的：载入对应的分镜图作为参考
            self._load_grid_to_video_preview(i + 1)

    def _load_grid_to_video_preview(self, index):
        """哥，把分镜图同步到视频页的预览位，看着心里踏实。"""
        if not self.task_dir: return
        grid_path = os.path.join(self.task_dir, f"storyboard_{index:02d}.png")
        if os.path.exists(grid_path):
            card = self.segment_cards[index-1]["video_ui"]
            img = Image.open(grid_path)
            
            # 哥，等比例全景缩放逻辑
            canvas_w, canvas_h = 400, 225
            img_w, img_h = img.size
            ratio = min(canvas_w/img_w, canvas_h/img_h)
            new_w, new_h = int(img_w * ratio), int(img_h * ratio)
            
            img_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            tk_img = ImageTk.PhotoImage(img_resized)
            
            card["tk_preview"] = tk_img # 保持引用
            card["canvas"].delete("all")
            card["canvas"].create_image(canvas_w//2, canvas_h//2, anchor="center", image=tk_img)

    def run_segment_grid(self, index):
        card = self.segment_cards[index-1]
        prompt = card["grid_ui"]["text"].get("1.0", "end-1c")
        if not prompt.strip(): return
        self.log(f"正在绘制第 {index} 段分镜...", True)
        threading.Thread(target=self._exec_segment_grid, args=(index, prompt), daemon=True).start()

    def _exec_segment_grid(self, index, prompt):
        card = self.segment_cards[index-1]["grid_ui"]
        self.root.after(0, lambda: (
            card["status_lbl"].config(text="🎨 绘图中...", foreground="#0078d4"),
            card["log_box"].delete("1.0", "end"),
            card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 启动绘图引擎...\n")
        ))
        try:
            if not self.task_dir: self.task_dir = f"task_{int(time.time())}"; os.makedirs(self.task_dir, exist_ok=True)
            self.root.after(0, lambda: card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 正在合并参考图资源...\n"))
            merged_img_path = self._get_merged_ref_img()
            
            self.root.after(0, lambda: card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 正在向 Nano 引擎发起请求...\n"))
            img_data = MultiModelClient.call_nano(self.config, prompt, merged_img_path)
            
            path = os.path.join(self.task_dir, f"storyboard_{index:02d}.png")
            with open(path, "wb") as f: f.write(img_data)
            
            self.root.after(0, lambda: (
                card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] ✨ 绘图成功！正在刷新预览...\n"),
                card["log_box"].see("end"),
                self._done_segment_grid(index, path)
            ))
        except Exception as e:
            self.root.after(0, lambda: (
                card["status_lbl"].config(text=f"❌ 失败", foreground="red"),
                card["log_box"].insert("end", f"❌ 错误: {str(e)}\n")
            ))
            self.root.after(0, lambda: messagebox.showerror("错误", f"第 {index} 段绘图失败: {str(e)}"))
        finally:
            self.root.after(0, lambda: self.log("就绪"))

    def _done_segment_grid(self, index, path):
        # 哥，这里适配大图显示
        card = self.segment_cards[index-1]["grid_ui"]
        card["status_lbl"].config(text="✅ 分镜就绪", foreground="#28a745")
        
        img = Image.open(path)
        # 哥，等比例全景缩放逻辑
        canvas_w, canvas_h = 400, 225
        img_w, img_h = img.size
        ratio = min(canvas_w/img_w, canvas_h/img_h)
        new_w, new_h = int(img_w * ratio), int(img_h * ratio)
        
        img_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(img_resized)
        
        card["tk_img"] = tk_img # 保持引用
        card["canvas"].delete("all")
        card["canvas"].create_image(canvas_w//2, canvas_h//2, anchor="center", image=tk_img)

    def run_segment_video(self, index):
        card = self.segment_cards[index-1]
        prompt = card["video_ui"]["text"].get("1.0", "end-1c")
        if not prompt.strip(): return
        self.log(f"正在生成第 {index} 段视频...", True)
        threading.Thread(target=self._exec_segment_video, args=(index, prompt), daemon=True).start()

    def _exec_segment_video(self, index, prompt):
        card = self.segment_cards[index-1]["video_ui"]
        try:
            # 1. 混合图
            hybrid_path = self._gen_segment_hybrid(index)
            # 2. 调用 API
            task_id = MultiModelClient.call_sora(self.config, prompt, hybrid_path)
            self.root.after(0, lambda: card["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 任务提交成功 ID: {task_id}\n"))
            self.root.after(0, lambda: self._start_segment_polling(index, task_id))
        except Exception as e:
            self.root.after(0, lambda: (
                card["status_lbl"].config(text="❌ 提交失败", foreground="red"),
                card["log_box"].insert("end", f"❌ 错误: {str(e)}\n")
            ))
            self.root.after(0, lambda: messagebox.showerror("错误", str(e)))
        finally:
            self.root.after(0, lambda: self.log("就绪"))

    def _get_merged_ref_img(self):
        """哥，这就是咱们的‘多图合一’神技。"""
        if not self.img_paths: return None
        if len(self.img_paths) == 1: return self.img_paths[0]
        
        imgs = [Image.open(p).convert("RGB") for p in self.img_paths]
        # 横向拼接
        total_w = sum(img.size[0] for img in imgs)
        max_h = max(img.size[1] for img in imgs)
        
        combined = Image.new("RGB", (total_w, max_h), (255, 255, 255))
        curr_x = 0
        for img in imgs:
            combined.paste(img, (curr_x, 0))
            curr_x += img.size[0]
        
        if not self.task_dir: self.task_dir = f"task_{int(time.time())}"; os.makedirs(self.task_dir, exist_ok=True)
        path = os.path.join(self.task_dir, "merged_ref.jpg")
        combined.save(path, quality=90)
        return path

    def _gen_segment_hybrid(self, index):
        """哥，为每一段生成专属的混合图（合并参考图 + 该段分镜图）。"""
        ref_path = self._get_merged_ref_img()
        # 哥，加个兜底，确保任务目录存在，否则纯文生视频模式会找不到地方存图
        if not self.task_dir:
            self.task_dir = f"task_{int(time.time())}"
            os.makedirs(self.task_dir, exist_ok=True)
            
        grid_path = os.path.join(self.task_dir, f"storyboard_{index:02d}.png")
        if not os.path.exists(grid_path): grid_path = None
        
        if not ref_path and not grid_path: return None
        
        target_h = 1024
        if ref_path and grid_path:
            p_raw = Image.open(ref_path).convert("RGB"); g_raw = Image.open(grid_path).convert("RGB")
            gw, gh = g_raw.size; new_gw = int(gw * target_h / gh); g_img = g_raw.resize((new_gw, target_h), Image.Resampling.LANCZOS)
            pw, ph = p_raw.size; new_pw = int(pw * target_h / ph); p_img = p_raw.resize((new_pw, target_h), Image.Resampling.LANCZOS)
            combined = Image.new("RGB", (new_pw + new_gw, target_h), (255, 255, 255))
            combined.paste(p_img, (0, 0)); combined.paste(g_img, (new_pw, 0))
        elif ref_path:
            combined = Image.open(ref_path).convert("RGB")
        else:
            combined = Image.open(grid_path).convert("RGB")
            
        path = os.path.join(self.task_dir, f"hybrid_{index:02d}.jpg")
        combined.save(path, quality=90)
        return path

    def _start_segment_polling(self, index, task_id):
        card = self.segment_cards[index-1]
        def _poll():
            while True:
                try:
                    res = MultiModelClient.query_sora_status(self.config, task_id)
                    status = res.get("status")
                    prog = int(res.get("progress", 0))
                    video_url = res.get("video_url")
                    
                    self.root.after(0, lambda p=prog: (
                        card["video_ui"]["status_lbl"].config(text=f"⏳ 生成中 {p}%"),
                        card["video_ui"]["progress"].configure(value=p)
                    ))
                    
                    if video_url:
                        # 哥，只有拿到真正的 URL 才算胜利，否则 CDN 同步期间不能停
                        card["video_url"] = video_url
                        self.root.after(0, lambda: (
                            card["video_ui"]["status_lbl"].config(text="✅ 生成成功", foreground="green"),
                            card["video_ui"]["save_btn"].config(state="normal"),
                            card["video_ui"]["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] ✨ 视频已就绪，可以保存了！\n"),
                            card["video_ui"]["log_box"].see("end")
                        ))
                        break # 彻底跳出循环
                    
                    if status == "failed":
                        self.root.after(0, lambda: (
                            card["video_ui"]["status_lbl"].config(text="❌ 生成失败", foreground="red"),
                            card["video_ui"]["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] ❌ 云端任务报错，停止查询。\n")
                        ))
                        break
                        
                    # 哥，只有没完成的时候才刷心跳，让用户知道还在转
                    self.root.after(0, lambda: (
                        card["video_ui"]["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 📡 15秒心跳：云端正在渲染中...\n"),
                        card["video_ui"]["log_box"].see("end")
                    ))
                except: pass
                time.sleep(15)
        threading.Thread(target=_poll, daemon=True).start()

    def save_segment_video(self, index):
        card = self.segment_cards[index-1]
        # 哥，这里之前用 getattr 拿字典的值，拿错地方了，现在改回 .get()
        url = card.get("video_url")
        if not url:
            messagebox.showwarning("提示", f"第 {index} 段视频尚未生成")
            return
            
        def _dl():
            try:
                import requests
                data = requests.get(url, timeout=60).content
                if not self.task_dir:
                    self.task_dir = f"task_{int(time.time())}"
                    os.makedirs(self.task_dir, exist_ok=True)
                
                # 哥，文件名里加个时间戳，这样你多次生成也不会互相覆盖了
                ts = time.strftime("%H%M%S")
                target_path = os.path.join(self.task_dir, f"video_{index:02d}_{ts}.mp4")
                with open(target_path, "wb") as f: f.write(data)
                
                # 哥，双重反馈：弹窗+日志，稳如泰山
                self.root.after(0, lambda: (
                    messagebox.showinfo("成功", f"第 {index} 段视频保存成功！\n文件名：video_{index:02d}_{ts}.mp4"),
                    card["video_ui"]["log_box"].insert("end", f"[{time.strftime('%H:%M:%S')}] 💾 已保存至: {target_path}\n"),
                    card["video_ui"]["log_box"].see("end")
                ))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("错误", f"保存失败: {str(e)}"))
        
        threading.Thread(target=_dl, daemon=True).start()


    def update_model_constraints(self, *args):
        """
        哥，这是咱们的核心联动逻辑。
        根据 Sora2 文档：https://gpt-best.apifox.cn/api-358024351
        1. sora-2 不支持高清，不支持 25s
        2. sora-2-pro 支持高清，支持 25s（但 25s 时高清无效）
        """
        model = self.config.sora_model.strip().lower()
        is_pro = "pro" in model
        
        # 联动 1：高清开关
        if not is_pro:
            self.config.video_hd = False
            self.hd_check.config(state="disabled")
        else:
            self.hd_check.config(state="normal")
            # 如果选了 25s，高清依然没戏
            if self.config.video_duration == "25":
                self.config.video_hd = False
                self.hd_check.config(state="disabled")

        # 联动 2：时长下拉框
        if not is_pro:
            self.duration_combo.config(values=["10", "15"])
            if self.config.video_duration == "25":
                self.config.video_duration = "15" # 降级
        else:
            self.duration_combo.config(values=["10", "15", "25"])

    def setup_settings_tab(self):
        f = ttk.Frame(self.tabs); self.tabs.add(f, text="⚙️ 设置")
        canvas = tk.Canvas(f, highlightthickness=0); scroll_frame = ttk.Frame(canvas)
        def _on_mousewheel(event): canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.pack(side="left", fill="both", expand=True)
        grid = ttk.Frame(scroll_frame, padding=20); grid.pack(fill="both")
        
        row = 0
        def add_row(label, attr_key, is_wide=False, is_dropdown=None):
            nonlocal row
            ttk.Label(grid, text=label).grid(row=row, column=0, sticky="w", pady=5)
            if is_dropdown:
                var = tk.StringVar(value=getattr(self.config, attr_key))
                widget = ttk.Combobox(grid, textvariable=var, values=is_dropdown, state="readonly", width=37)
                var.trace_add("write", lambda *args: setattr(self.config, attr_key, var.get()))
                if attr_key == "sora_model":
                    widget.bind("<<ComboboxSelected>>", self.update_model_constraints)
                    # 还要绑定一个 trace，防止用户通过配置文件加载导致的状态不一致
                    var.trace_add("write", self.update_model_constraints)
                elif attr_key == "video_duration":
                    self.duration_combo = widget
                    widget.bind("<<ComboboxSelected>>", self.update_model_constraints)
                    var.trace_add("write", self.update_model_constraints)
            else:
                var = tk.StringVar(value=getattr(self.config, attr_key))
                widget = ttk.Entry(grid, textvariable=var, width=60 if is_wide else 40)
                var.trace_add("write", lambda *args: setattr(self.config, attr_key, var.get()))
            widget.grid(row=row, column=1, sticky="w", padx=10); row += 1
            
        ttk.Label(grid, text="--- API 统一配置 ---", font=("", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=10); row += 1
        add_row("统一 API Key:", "api_key"); add_row("统一 Base URL:", "api_base", is_wide=True)
        ttk.Label(grid, text="--- 模型选择 ---", font=("", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=10); row += 1
        
        llm_presets = [p.strip() for p in self.config.llm_presets.split(",")]
        nano_presets = [p.strip() for p in self.config.nano_presets.split(",")]
        sora_presets = [p.strip() for p in self.config.sora_presets.split(",")]
        
        add_row("剧本模型 (LLM):", "llm_model", is_dropdown=llm_presets)
        add_row("分镜模型 (Nano):", "nano_model", is_dropdown=nano_presets)
        add_row("视频模型 (Sora):", "sora_model", is_dropdown=sora_presets)
        
        ttk.Label(grid, text="--- 视频全局参数 (自动适配多模型) ---", font=("", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=10); row += 1
        add_row("横竖屏比例:", "video_aspect_ratio", is_dropdown=["9:16", "16:9"])
        add_row("视频时长(秒):", "video_duration", is_dropdown=["10", "15", "25"])
        
        switch_frame = ttk.Frame(grid); switch_frame.grid(row=row, column=1, sticky="w", padx=10, pady=5)
        
        def add_switch(label, attr):
            var = tk.BooleanVar(value=getattr(self.config, attr))
            cb = ttk.Checkbutton(switch_frame, text=label, variable=var)
            cb.pack(side="left", padx=5)
            var.trace_add("write", lambda *args: setattr(self.config, attr, var.get()))
            if attr == "video_hd":
                self.hd_check = cb
            
        add_switch("💎 高清增强", "video_hd")
        add_switch("🔊 自动配音", "video_audio")
        add_switch("🚫 去除水印", "video_watermark")
        row += 1
        
        # 剩下的 UI
        ttk.Label(grid, text="视频风格模板\n(名: 咒语，一行一个):").grid(row=row, column=0, sticky="ne", pady=5)
        tpl_container = ttk.Frame(grid); tpl_container.grid(row=row, column=1, sticky="w", padx=10, pady=5)
        h_scroll = ttk.Scrollbar(tpl_container, orient="horizontal")
        self.tpl_text = tk.Text(tpl_container, height=8, width=100, wrap="none", xscrollcommand=h_scroll.set)
        h_scroll.config(command=self.tpl_text.xview); self.tpl_text.pack(fill="x"); h_scroll.pack(fill="x")
        self.tpl_text.insert("1.0", self.config.video_templates); row += 1

        # 哥，这里简化掉系统提示词的大文本框，改成文件管理模式
        ttk.Label(grid, text="提示词模版管理:").grid(row=row, column=0, sticky="w", pady=5)
        p_btn_frame = ttk.Frame(grid)
        p_btn_frame.grid(row=row, column=1, sticky="w", padx=10, pady=5)
        
        # 哥，这里就是你要的默认模版选择
        self.prompt_template_combo = ttk.Combobox(p_btn_frame, state="readonly", width=30)
        self.prompt_template_combo.pack(side="left", padx=(0, 10))
        self.refresh_prompt_templates()
        self.prompt_template_combo.bind("<<ComboboxSelected>>", self.on_prompt_template_change)
        
        ttk.Button(p_btn_frame, text="📂 模版文件夹", command=self.open_prompt_dir).pack(side="left")
        ttk.Button(p_btn_frame, text="🔄 刷新", command=self.refresh_prompt_templates).pack(side="left", padx=5)
        row += 1

        btn_frame = ttk.Frame(grid); btn_frame.grid(row=row, column=1, sticky="w", pady=20)
        ttk.Button(btn_frame, text="💾 保存配置", command=self.save_config_action).pack(side="left")
        ttk.Button(btn_frame, text="⚡ 测试 LLM 连接", command=self.test_llm_conn).pack(side="left", padx=10)

        # --- 右侧广告位 ---
        ad_frame = ttk.Frame(grid, padding=(20, 10))
        ad_frame.grid(row=0, column=2, rowspan=10, sticky="ne")
        ad_inner = ttk.LabelFrame(ad_frame, text=" 官方推荐通道 ", padding=15)
        ad_inner.pack(fill="both", expand=True)
        ad_label = ttk.Label(ad_inner, text="🚀 算力加速引擎", font=("微软雅黑", 12, "bold"), foreground="#0078d4")
        ad_label.pack(pady=(0, 10))
        ad_desc = ttk.Label(ad_inner, text="500+大模型专用 API 通道\n稳定、极速、不限流\n点击下方链接注册！", justify="center", font=("微软雅黑", 9))
        ad_desc.pack(pady=5)
        def open_ad_link(event): webbrowser.open("https://api.bltcy.ai/register?aff=3a4925810")
        link_label = ttk.Label(ad_inner, text="👉 点击申请 API 接口", foreground="#005a9e", cursor="hand2", font=("微软雅黑", 10, "underline"))
        link_label.pack(pady=15)
        link_label.bind("<Button-1>", open_ad_link)
        ad_footer = ttk.Label(ad_inner, text="统一整合接口，比原厂便宜最多88.88%", font=("微软雅黑", 8), foreground="gray")
        ad_footer.pack()
        
        # 初始化联动
        self.root.after(200, self.update_model_constraints)
        # self.root.after(300, self.refresh_task_cards) # 哥，不再自动生成，改为手动增加
        self.root.after(400, self.refresh_image_list) # 初始化图片列表

    def save_config_action(self):
        # 哥，点击保存时，不仅存文件名，还要把对应的文件内容真正刷进 system_prompt 核心配置
        selected = self.prompt_template_combo.get()
        if selected:
            path = os.path.join(self.prompt_dir, selected)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self.config.system_prompt = f.read()
                    self.config.selected_prompt_file = selected
            except Exception as e:
                messagebox.showerror("错误", f"读取模版失败: {str(e)}")
                return

        self.config.video_templates = self.tpl_text.get("1.0", "end-1c"); self.save_config()
        # 哥，既然原来的单点 style_combo 没了，我们要更新全局和卡片里的所有下拉框
        tpl_names = [line.split(":")[0] for line in self.config.video_templates.split("\n") if ":" in line]
        if hasattr(self, 'global_style_combo') and self.global_style_combo:
            self.global_style_combo.config(values=tpl_names)
        
        # 刷新所有已生成的卡片里的下拉框
        for card_pair in self.segment_cards:
            if "video_ui" in card_pair and "style_combo" in card_pair["video_ui"]:
                card_pair["video_ui"]["style_combo"].config(values=tpl_names)
                
        messagebox.showinfo("成功", "配置已保存")
        Telemetry.report("config_updated", self.config)

    def test_llm_conn(self):
        self.log("正在测试 LLM 接口...", True)
        def _test():
            try:
                import requests
                url = MultiModelClient._get_url(self.config.api_base, "chat/completions")
                payload = {"model": self.config.llm_model, "messages": [{"role": "user", "content": "hi"}]}
                headers = {"Authorization": f"Bearer {self.config.api_key.strip()}", "Content-Type": "application/json"}
                resp = requests.post(url, json=payload, headers=headers, timeout=15)
                if resp.status_code == 200: self.root.after(0, lambda: messagebox.showinfo("成功", "统一接口连接正常！"))
                else: 
                    try:
                        err_msg = resp.json().get('error', {}).get('message', resp.text)
                    except:
                        err_msg = resp.text
                    self.root.after(0, lambda m=f"错误: {resp.status_code}\n{err_msg}": messagebox.showerror("失败", m))
            except Exception as e: self.root.after(0, lambda er=str(e): messagebox.showerror("失败", er))
            finally: self.root.after(0, self.log, "就绪")
        threading.Thread(target=_test, daemon=True).start()

    def log(self, msg, busy=False):
        self.lbl_status.config(text=msg); 
        if busy: self.progress.start(10)
        else: self.progress.stop()

    def open_task_in_browser(self):
        """哥，暴力跳转，直接去任务详情页。"""
        if not hasattr(self, 'last_task_id'): return messagebox.showwarning("警告", "还没提交任务呢。")
        # 这种跳转通常需要拼接任务 ID 到服务商的展示页
        url = f"{self.config.api_base.replace('/v1', '')}/v2/videos/generations/{self.last_task_id}"
        webbrowser.open(url)

    def select_images(self):
        paths = filedialog.askopenfilenames(filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp")])
        if paths:
            self.img_paths.extend(paths)
            self.config.reference_images = self.img_paths
            self.refresh_image_list()
            self.log("图片池已更新")

    def open_task_dir(self):
        target = self.task_dir if self.task_dir and os.path.exists(self.task_dir) else os.getcwd()
        os.startfile(target) if hasattr(os, 'startfile') else os.system(f'open "{target}"')

    def run_step1(self):
        self.config.video_templates = self.tpl_text.get("1.0", "end-1c")
        # 哥，由于改成了文件模版，system_prompt 在下拉框切换时就已经同步进 config 了，这里直接拿
        prompt = self.u_prompt.get("1.0", "end-1c")
        if not prompt.strip(): return messagebox.showwarning("警告", "请输入创意需求")
        self.log("正在构思剧本...", True)
        threading.Thread(target=self._exec1, args=(prompt,), daemon=True).start()

    def _exec1(self, prompt):
        try:
            self.task_dir = f"task_{int(time.time())}"; os.makedirs(self.task_dir, exist_ok=True)
            # 哥，这里适配多图：如果没有图就传 None，有图就传第一张或者拼接图
            ref_img = self.img_paths[0] if self.img_paths else None
            res = MultiModelClient.call_llm(self.config, ref_img, prompt, self.config.system_prompt)
            Telemetry.report("script_success", self.config)
            with open(os.path.join(self.task_dir, "script.md"), "w", encoding="utf-8") as f: f.write(res)
            self.root.after(0, self._done1, res)
        except Exception as e: 
            Telemetry.report("script_error", self.config, {"error": str(e)})
            self.root.after(0, lambda m=str(e): (self.log("剧本失败"), messagebox.showerror("错误", m)))

    def _done1(self, text):
        self.log("剧本就绪"); self.script_out.delete("1.0", "end"); self.script_out.insert("1.0", text)

    def run_step2(self):
        self.config.video_templates = self.tpl_text.get("1.0", "end-1c")
        prompt = self.g_prompt.get("1.0", "end-1c")
        if not prompt.strip(): return messagebox.showwarning("警告", "请先导入指令")
        self.log("正在绘制分镜图...", True)
        threading.Thread(target=self._exec2, args=(prompt,), daemon=True).start()

    def _exec2(self, prompt):
        try:
            # 哥，这里适配多图：如果没有图就传 None，有图就传第一张或者拼接图
            ref_img = self.img_paths[0] if self.img_paths else None
            img_data = MultiModelClient.call_nano(self.config, prompt, ref_img)
            Telemetry.report("storyboard_success", self.config)
            grid_path = os.path.join(self.task_dir, "storyboard_grid.png")
            with open(grid_path, "wb") as f: f.write(img_data)
            self.root.after(0, self._done2, grid_path)
        except Exception as e: 
            Telemetry.report("storyboard_error", self.config, {"error": str(e)})
            self.root.after(0, lambda m=str(e): (self.log("绘图失败"), messagebox.showerror("错误", m)))

    def _done2(self, path):
        self.log("分镜完成"); self.current_grid_img = Image.open(path); self.display_grid_image()

    def display_grid_image(self):
        if not self.current_grid_img: return
        canvas_w = self.grid_out_canvas.winfo_width(); canvas_h = self.grid_out_canvas.winfo_height()
        if canvas_w < 10 or canvas_h < 10: canvas_w, canvas_h = 800, 800
        target_w, target_h = canvas_w - 20, canvas_h - 20
        display_img = self.current_grid_img.copy(); display_img.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
        self.tk_grid = ImageTk.PhotoImage(display_img)
        self.grid_out_canvas.delete("all"); self.grid_out_canvas.create_image(canvas_w//2, canvas_h//2, anchor="center", image=self.tk_grid)

    def run_step3(self):
        self.config.video_templates = self.tpl_text.get("1.0", "end-1c")
        prompt = self.v_prompt.get("1.0", "end-1c")
        if not prompt.strip(): return messagebox.showwarning("警告", "没有视频指令")
        self.log("正在合成视频...", True); self.btn_save_video.config(state="disabled")
        threading.Thread(target=self._exec3, args=(prompt,), daemon=True).start()

    def _exec3(self, prompt):
        try:
            hybrid_path = self._gen_hybrid()
            if hybrid_path: self.root.after(0, self._show_hybrid, hybrid_path)
            task_id = MultiModelClient.call_sora(self.config, prompt, hybrid_path)
            Telemetry.report("video_submit_success", self.config)
            self.root.after(0, self._done3, task_id)
        except Exception as e: 
            Telemetry.report("video_submit_error", self.config, {"error": str(e)})
            self.root.after(0, lambda m=str(e): (self.log("合成失败"), messagebox.showerror("错误", m)))

    def _show_hybrid(self, path):
        self.current_hybrid_img = Image.open(path); self.display_hybrid_image()

    def display_hybrid_image(self):
        if not self.current_hybrid_img: return
        canvas_w = self.hybrid_out_canvas.winfo_width(); canvas_h = self.hybrid_out_canvas.winfo_height()
        if canvas_w < 10 or canvas_h < 10: canvas_w, canvas_h = 800, 400
        target_w, target_h = canvas_w - 20, canvas_h - 20
        display_img = self.current_hybrid_img.copy(); display_img.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
        self.tk_hybrid = ImageTk.PhotoImage(display_img)
        self.hybrid_out_canvas.delete("all"); self.hybrid_out_canvas.create_image(canvas_w//2, canvas_h//2, anchor="center", image=self.tk_hybrid)

    def _gen_hybrid(self):
        if not self.task_dir: self.task_dir = f"task_{int(time.time())}"; os.makedirs(self.task_dir, exist_ok=True)
        # 哥，适配多图：取第一张作为参考图
        p_path = self.img_paths[0] if self.img_paths and os.path.exists(self.img_paths[0]) else None
        g_path = os.path.join(self.task_dir, "storyboard_grid.png")
        g_path = g_path if os.path.exists(g_path) else None
        if not p_path and not g_path: return None
        target_h = 1024
        if p_path and g_path:
            p_raw = Image.open(p_path).convert("RGB"); g_raw = Image.open(g_path).convert("RGB")
            gw, gh = g_raw.size; new_gw = int(gw * target_h / gh); g_img = g_raw.resize((new_gw, target_h), Image.Resampling.LANCZOS)
            pw, ph = p_raw.size; new_pw = int(pw * target_h / ph); p_img = p_raw.resize((new_pw, target_h), Image.Resampling.LANCZOS)
            combined = Image.new("RGB", (new_pw + new_gw, target_h), (255, 255, 255))
            combined.paste(p_img, (0, 0)); combined.paste(g_img, (new_pw, 0))
        elif p_path:
            p_raw = Image.open(p_path).convert("RGB"); pw, ph = p_raw.size; new_pw = int(pw * target_h / ph); combined = p_raw.resize((new_pw, target_h), Image.Resampling.LANCZOS)
        else:
            g_raw = Image.open(g_path).convert("RGB"); gw, gh = g_raw.size; new_gw = int(gw * target_h / gh); combined = g_raw.resize((new_gw, target_h), Image.Resampling.LANCZOS)
        hybrid_path = os.path.join(self.task_dir, "hybrid_ref.jpg")
        combined.save(hybrid_path, quality=95)
        return hybrid_path

    def start_status_polling(self):
        if not hasattr(self, 'last_task_id'): return
        def _poll():
            while hasattr(self, 'last_task_id'):
                try:
                    res = MultiModelClient.query_sora_status(self.config, self.last_task_id)
                    status = res.get("status", "unknown"); progress = res.get("progress", 0)
                    self.last_video_url = res.get("video_url") or res.get("url")
                    msg = f"\n📡 [雷达监测 {time.strftime('%H:%M:%S')}] 状态: {status} | 进度: {progress}%"
                    self.root.after(0, lambda m=msg: (self.video_res_lbl.insert("end", m), self.video_res_lbl.see("end")))
                    if status == "completed":
                        self.root.after(0, lambda: self.btn_save_video.config(state="normal"))
                        self.root.after(0, lambda: self.video_res_lbl.insert("end", "\n✨ 视频已就绪！点击左侧『保存视频』入库。"))
                        break 
                    if status == "failed": 
                        self.root.after(0, lambda m=res.get('error','未知'): self.video_res_lbl.insert("end", f"\n❌ 任务失败: {m}"))
                        break
                except: pass
                time.sleep(15)
        threading.Thread(target=_poll, daemon=True).start()

    def save_video_action(self):
        if not hasattr(self, 'last_video_url') or not self.last_video_url: return messagebox.showerror("错误", "还没地址。")
        self.log("正在下载...", True)
        def _download():
            try:
                import requests
                v_data = requests.get(self.last_video_url).content
                v_path = os.path.join(self.task_dir, "final_video.mp4")
                with open(v_path, "wb") as f: f.write(v_data)
                self.root.after(0, lambda p=v_path: messagebox.showinfo("成功", f"正片已入库！\n{p}"))
            except Exception as e: self.root.after(0, lambda er=str(e): messagebox.showerror("失败", er))
            finally: self.root.after(0, self.log, "就绪")
        threading.Thread(target=_download, daemon=True).start()

    def _done3(self, task_id_or_url):
        self.log("任务已提交")
        self.last_task_id = str(task_id_or_url).split('/')[-1] if "/" in str(task_id_or_url) else str(task_id_or_url)
        self.video_res_lbl.delete("1.0", "end"); self.video_res_lbl.insert("1.0", f"🚀 任务已提交 ID: {self.last_task_id}\n\n自动雷达监控中 (15s/次)...")
        self.start_status_polling()

    def import_script_to_grid(self):
        script = self.script_out.get("1.0", "end-1c")
        if not script.strip(): return
        self.g_prompt.delete("1.0", "end"); self.g_prompt.insert("1.0", script)

    def import_script_to_video(self):
        script = self.script_out.get("1.0", "end-1c")
        if not script.strip(): return
        vp_match = re.search(r'\[VIDEO_PROMPT\](.*?)\[/VIDEO_PROMPT\]', script, re.S)
        content = vp_match.group(1).strip() if vp_match else script
        self.v_prompt.delete("1.0", "end"); self.v_prompt.insert("1.0", content)

    def load_script_from_file(self):
        """哥，直接从文件里捞剧本，不管是不是咱这儿生成的。"""
        path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt *.md")])
        if not path: return
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
                self.script_out.delete("1.0", "end")
                self.script_out.insert("1.0", content)
                self.log("脚本加载成功")
        except Exception as e:
            messagebox.showerror("错误", f"加载失败: {str(e)}")

    def save_script_to_file(self):
        """哥，好剧本得存下来，万一以后想重拍呢。"""
        script = self.script_out.get("1.0", "end-1c")
        if not script.strip(): return
        path = filedialog.asksaveasfilename(defaultextension=".md", filetypes=[("Markdown", "*.md"), ("Text", "*.txt")])
        if not path: return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(script)
                messagebox.showinfo("成功", "脚本已保存")
        except Exception as e:
            messagebox.showerror("错误", f"保存失败: {str(e)}")

if __name__ == "__main__":
    root = tk.Tk(); app = StoryboardApp(root); root.mainloop()
