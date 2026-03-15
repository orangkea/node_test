#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YouTube Downloader - Simple Edition
"""
import os
import sys
import queue
import threading
import subprocess
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print("[ERROR] yt-dlp 설치 필요: pip install yt-dlp")
    sys.exit(1)

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ========== 설정 ==========
FORMATS = {
    "최고화질 (MP4)": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]",
    "720p": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720]",
    "480p": "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480]",
    "오디오 (MP3)": "bestaudio/best"
}

# ========== 다운로더 ==========
class Downloader:
    def __init__(self, output_dir, quality, log_callback):
        self.output_dir = Path(output_dir)
        self.quality = quality
        self.log = log_callback
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def download(self, url):
        try:
            is_audio = self.quality == "오디오 (MP3)"
            
            ydl_opts = {
                "format": FORMATS[self.quality],
                "outtmpl": str(self.output_dir / "%(title)s.%(ext)s"),
                "progress_hooks": [self._progress_hook],
                "quiet": True,
                "no_warnings": True,
                "nocheckcertificate": True,
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            }
            
            if is_audio:
                ydl_opts["postprocessors"] = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }]
            else:
                ydl_opts["merge_output_format"] = "mp4"
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                if not info:
                    self.log("❌ 비디오 정보를 가져올 수 없습니다")
                    return False
                
                if "entries" in info:
                    self.log(f"📋 플레이리스트: {len(info['entries'])}개")
                    for idx, entry in enumerate(info["entries"], 1):
                        if entry:
                            self.log(f"[{idx}/{len(info['entries'])}] {entry.get('title', 'Unknown')[:50]}")
                            ydl.download([entry["webpage_url"]])
                else:
                    title = info.get("title", "Unknown")
                    self.log(f"📹 {title[:60]}")
                    ydl.download([url])
                
                self.log("✅ 완료\n")
                return True
                
        except Exception as e:
            self.log(f"❌ 오류: {str(e)}\n")
            return False
    
    def _progress_hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            
            if total > 0:
                percent = (downloaded / total) * 100
                self.log(f"  ⏳ {percent:.1f}%", update=True)
        
        elif d["status"] == "finished":
            self.log(f"  ✓ 저장 완료")

# ========== 워커 ==========
class DownloadWorker(threading.Thread):
    def __init__(self, urls, output_dir, quality, log_queue):
        super().__init__(daemon=True)
        self.urls = urls
        self.output_dir = output_dir
        self.quality = quality
        self.log_q = log_queue
        
    def run(self):
        downloader = Downloader(
            self.output_dir,
            self.quality,
            lambda msg, update=False: self.log_q.put(("UPDATE" if update else "LOG", msg))
        )
        
        total = len(self.urls)
        success = 0
        
        self.log_q.put(("LOG", f"🚀 {total}개 다운로드 시작\n"))
        
        for idx, url in enumerate(self.urls, 1):
            self.log_q.put(("LOG", f"\n[{idx}/{total}] {url[:60]}"))
            if downloader.download(url):
                success += 1
        
        self.log_q.put(("LOG", f"\n완료: {success}/{total}"))
        self.log_q.put(("DONE", None))

# ========== GUI ==========
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Downloader")
        self.geometry("500x600")
        self.configure(bg="#f5f5f5")
        self.resizable(True, True)
        self.minsize(450, 500)
        
        self.log_q = queue.Queue()
        self.worker = None
        self.last_log_line = None
        
        self._build_ui()
        self._poll_queues()
    
    def _build_ui(self):
        # 헤더
        header = tk.Frame(self, bg="#34495e", height=60)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        tk.Label(
            header,
            text="🎬 YouTube Downloader",
            font=("Arial", 18, "bold"),
            bg="#34495e",
            fg="white"
        ).pack(expand=True)
        
        # 메인
        main = tk.Frame(self, bg="#f5f5f5")
        main.pack(fill="both", expand=True, padx=20, pady=20)
        
        # URL 입력
        tk.Label(
            main,
            text="URL",
            font=("Arial", 10, "bold"),
            bg="#f5f5f5",
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.url_var = tk.StringVar()
        tk.Entry(
            main,
            textvariable=self.url_var,
            font=("Arial", 10),
            relief="solid",
            borderwidth=1
        ).pack(fill="x", pady=(0, 15))
        
        # 저장 폴더
        tk.Label(
            main,
            text="저장 폴더",
            font=("Arial", 10, "bold"),
            bg="#f5f5f5",
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        folder_frame = tk.Frame(main, bg="#f5f5f5")
        folder_frame.pack(fill="x", pady=(0, 15))
        
        self.path_var = tk.StringVar(value=str(Path.home() / "Downloads" / "YouTube"))
        
        tk.Entry(
            folder_frame,
            textvariable=self.path_var,
            font=("Arial", 10),
            relief="solid",
            borderwidth=1
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        tk.Button(
            folder_frame,
            text="찾기",
            command=self._browse_folder,
            bg="#3498db",
            fg="white",
            relief="flat",
            cursor="hand2",
            font=("Arial", 9),
            padx=15,
            pady=5
        ).pack(side="left")
        
        # 화질
        tk.Label(
            main,
            text="화질",
            font=("Arial", 10, "bold"),
            bg="#f5f5f5",
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.quality_var = tk.StringVar(value="최고화질 (MP4)")
        ttk.Combobox(
            main,
            textvariable=self.quality_var,
            values=list(FORMATS.keys()),
            state="readonly",
            font=("Arial", 10)
        ).pack(fill="x", pady=(0, 20))
        
        # 버튼
        btn_frame = tk.Frame(main, bg="#f5f5f5")
        btn_frame.pack(fill="x", pady=(0, 15))
        
        self.download_btn = tk.Button(
            btn_frame,
            text="⬇️ 다운로드",
            command=self._start_download,
            font=("Arial", 12, "bold"),
            bg="#27ae60",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=30,
            pady=10
        )
        self.download_btn.pack(side="left", padx=(0, 10))
        
        tk.Button(
            btn_frame,
            text="📂 폴더 열기",
            command=self._open_folder,
            font=("Arial", 10),
            bg="#95a5a6",
            fg="white",
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=10
        ).pack(side="left")
        
        # 상태
        self.status_label = tk.Label(
            main,
            text="대기 중...",
            font=("Arial", 9),
            bg="#f5f5f5",
            fg="#7f8c8d",
            anchor="w"
        )
        self.status_label.pack(fill="x", pady=(0, 10))
        
        # 로그
        log_frame = tk.Frame(main, bg="#ecf0f1", relief="solid", borderwidth=1)
        log_frame.pack(fill="both", expand=True)
        
        self.log_text = tk.Text(
            log_frame,
            font=("Consolas", 9),
            bg="#2c3e50",
            fg="#ecf0f1",
            relief="flat",
            wrap="word",
            padx=10,
            pady=10
        )
        
        scrollbar = tk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        
        self.log_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        self.log("YouTube Downloader - 준비 완료")
        self.log("URL을 입력하고 다운로드 버튼을 누르세요\n")
    
    def log(self, message):
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
    
    def _browse_folder(self):
        folder = filedialog.askdirectory(initialdir=self.path_var.get())
        if folder:
            self.path_var.set(folder)
    
    def _open_folder(self):
        path = Path(self.path_var.get())
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
        
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])
    
    def _start_download(self):
        url_input = self.url_var.get().strip()
        
        if not url_input:
            messagebox.showwarning("입력 오류", "URL을 입력해주세요")
            return
        
        # URL 파싱
        import re
        urls = [
            url.strip() 
            for url in re.split('[,;\\s]+', url_input)
            if url.strip() and url.strip().startswith("http")
        ]
        
        if not urls:
            messagebox.showwarning("입력 오류", "유효한 URL을 입력해주세요")
            return
        
        # 시작
        self.download_btn.config(state="disabled", text="⏳ 다운로드 중...")
        self.status_label.config(text="다운로드 중...", fg="#3498db")
        self.log_text.delete("1.0", "end")
        
        self.worker = DownloadWorker(
            urls,
            self.path_var.get(),
            self.quality_var.get(),
            self.log_q
        )
        self.worker.start()
    
    def _poll_queues(self):
        try:
            while True:
                msg_type, msg = self.log_q.get_nowait()
                
                if msg_type == "UPDATE":
                    if self.last_log_line:
                        self.log_text.delete(self.last_log_line, "end")
                    self.log(msg)
                    self.last_log_line = f"{self.log_text.index('end-1c linestart')}"
                    
                elif msg_type == "LOG":
                    self.log(msg)
                    self.last_log_line = None
                    
                elif msg_type == "DONE":
                    self.download_btn.config(state="normal", text="⬇️ 다운로드")
                    self.status_label.config(text="✅ 완료", fg="#27ae60")
                    break
        except queue.Empty:
            pass
        
        self.after(100, self._poll_queues)

# ========== 실행 ==========
if __name__ == "__main__":
    app = App()
    app.mainloop()
