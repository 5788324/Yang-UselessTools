import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import threading
import urllib.parse
import os
import sys
import re
import subprocess
import json
import csv

# PyInstaller hooks set PLAYWRIGHT_BROWSERS_PATH to the temporary _MEI folder.
# We must override it to use the persistent system folder so downloads aren't lost.
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "ms-playwright")

from playwright.sync_api import sync_playwright

class JavdbScraperApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Javdb Magnet 批量提取工具")
        self.root.geometry("600x520")
        
        # Load Config
        self.config_file = "scraper_config.json"
        last_url = ""
        last_dir = ""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    last_url = cfg.get("url", "")
                    last_dir = cfg.get("dir", "")
            except:
                pass
        
        # URL Input
        ttk.Label(root, text="JavDB 列表地址:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.url_entry = ttk.Entry(root, width=50)
        self.url_entry.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.url_entry.insert(0, last_url)
        
        # Save Directory
        ttk.Label(root, text="保存至文件夹:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        dir_frame = ttk.Frame(root)
        dir_frame.grid(row=1, column=1, sticky="w")
        
        self.dir_entry = ttk.Entry(dir_frame, width=40)
        self.dir_entry.pack(side="left", padx=(10, 5))
        self.dir_entry.insert(0, last_dir)
        ttk.Button(dir_frame, text="浏览", command=self.browse_dir).pack(side="left")
        
        # Headless Toggle
        self.headless_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(root, text="隐藏浏览器窗口 (无头模式) - 注：开启后遇到盾可能会失败", variable=self.headless_var).grid(row=2, column=1, padx=10, sticky="w")
        
        # Start Button & Merge Button
        btn_frame = ttk.Frame(root)
        btn_frame.grid(row=3, column=1, pady=15, sticky="w")
        
        self.start_btn = ttk.Button(btn_frame, text="开始提取", command=self.start_scraping_thread)
        self.start_btn.pack(side="left", padx=(0, 10))
        
        self.merge_btn = ttk.Button(btn_frame, text="合并本目录所有TXT", command=self.merge_txts)
        self.merge_btn.pack(side="left")
        
        # Progress Bar
        self.progress = ttk.Progressbar(root, orient="horizontal", length=400, mode="determinate")
        self.progress.grid(row=4, column=0, columnspan=2, padx=10, pady=(0, 10))
        
        # Log Output
        self.log_area = scrolledtext.ScrolledText(root, width=70, height=15, state='disabled')
        self.log_area.grid(row=5, column=0, columnspan=2, padx=10, pady=10, sticky="nsew")
        
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(5, weight=1)
        
        self.is_scraping = False

    def browse_dir(self):
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.dir_entry.delete(0, tk.END)
            self.dir_entry.insert(0, folder_selected)

    def merge_txts(self):
        save_dir = self.dir_entry.get().strip()
        if not os.path.isdir(save_dir):
            messagebox.showerror("错误", "保存目录不存在！")
            return
            
        merged_file_path = os.path.join(save_dir, "_全部磁力合并.txt")
        count = 0
        
        try:
            with open(merged_file_path, "w", encoding="utf-8") as out_f:
                for filename in os.listdir(save_dir):
                    if filename.endswith(".txt") and filename != "_全部磁力合并.txt" and not filename.startswith("_"):
                        filepath = os.path.join(save_dir, filename)
                        with open(filepath, "r", encoding="utf-8") as in_f:
                            content = in_f.read().strip()
                            if content:
                                out_f.write(content + "\n")
                                count += 1
            self.log(f"[成功] 已将 {count} 个磁力链接合并到: _全部磁力合并.txt")
            messagebox.showinfo("成功", f"合并完成，共包含 {count} 条磁力链接！")
        except Exception as e:
            self.log(f"[错误] 合并文件时失败: {e}")

    def log(self, message):
        self.log_area.config(state='normal')
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.log_area.config(state='disabled')
        self.root.update_idletasks()

    def start_scraping_thread(self):
        url = self.url_entry.get().strip()
        save_dir = self.dir_entry.get().strip()
        headless = self.headless_var.get()
        
        if not url or not save_dir:
            messagebox.showerror("错误", "请填写完整的地址和保存文件夹！")
            return
            
        if not os.path.exists(save_dir):
            try:
                os.makedirs(save_dir)
            except Exception as e:
                messagebox.showerror("错误", f"创建文件夹失败: {e}")
                return
                
        # Save config
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump({"url": url, "dir": save_dir}, f)
        except:
            pass

        self.is_scraping = True
        self.start_btn.config(state="disabled")
        self.log_area.config(state='normal')
        self.log_area.delete(1.0, tk.END)
        self.log_area.config(state='disabled')
        
        self.log("="*40)
        self.log("开始任务...")
        self.log(f"目标: {url}")
        self.log(f"保存至: {save_dir}")
        self.log(f"浏览器模式: {'隐藏' if headless else '显示'}")
        
        # Reset progress bar
        self.progress['value'] = 0
        
        threading.Thread(target=self.scrape_task, args=(url, save_dir, headless), daemon=True).start()

    def scrape_task(self, start_url, save_dir, headless):
        self.history_file = os.path.join(save_dir, "_抓取历史记录.txt")
        self.csv_file = os.path.join(save_dir, "_全部磁力汇总表.csv")
        self.history = set()
        if os.path.exists(self.history_file):
            with open(self.history_file, "r", encoding="utf-8") as f:
                for line in f:
                    self.history.add(line.strip())
                    
        # Initialize CSV
        if not os.path.exists(self.csv_file):
            with open(self.csv_file, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["番号/ID", "影片名", "文件大小(GB)", "磁力链接", "网页地址"])
                    
        self.failed_urls = []
        
        try:
            with sync_playwright() as p:
                self.log("[信息] 正在极速调用本地 Edge 浏览器 (纯净0缓存模式)...")
                try:
                    browser = p.chromium.launch(headless=headless, channel="msedge")
                except Exception as e:
                    self.log(f"[致命错误] 无法启动本地 Edge 浏览器: {e}\n提示: 必须在电脑上安装有 Microsoft Edge。")
                    return
                    
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
                
                # 为列表页和详情页分别创建独立的标签页，防止相互干扰
                list_page = context.new_page()
                video_page = context.new_page()
                
                # 开启视频页的请求拦截，屏蔽图片/媒体以极大加快加载速度
                video_page.route("**/*", lambda route: route.abort() if route.request.resource_type in ["image", "media", "font"] else route.continue_())
                
                # Base URL for resolving relative links
                parsed_start_url = urllib.parse.urlparse(start_url)
                base_url = f"{parsed_start_url.scheme}://{parsed_start_url.netloc}"
                
                current_list_url = start_url
                page_num = 1
                all_video_urls = []
                
                # --- 阶段一：极速全局扫描 ---
                self.log(">>> [阶段一] 开始极速扫描整个系列的所有列表页...")
                while current_list_url:
                    self.log(f"--- 正在扫描第 {page_num} 页 ---")
                    
                    video_links = []
                    next_page_href = None
                    
                    for retry in range(3):
                        try:
                            list_page.goto(current_list_url, timeout=45000, wait_until="domcontentloaded")
                            # 预留时间给 Cloudflare 刷新
                            list_page.wait_for_timeout(3000)
                            
                            # 智能等待列表元素出现
                            list_page.wait_for_selector('a[href^="/v/"]', timeout=15000)
                            
                            video_links = list_page.eval_on_selector_all('a[href^="/v/"]', 'elements => elements.map(e => e.getAttribute("href"))')
                            video_links = list(set([l for l in video_links if l.startswith('/v/') and '?' not in l and '#' not in l]))
                            
                            # 寻找下一页
                            next_page_href = list_page.evaluate('''() => {
                                let nextBtn = document.querySelector('a[rel="next"]') || document.querySelector('.pagination-next') || document.querySelector('.pagination a.next');
                                return nextBtn ? nextBtn.getAttribute('href') : null;
                            }''')
                            break  # 成功提取，跳出重试循环
                            
                        except Exception as e:
                            if retry < 2:
                                self.log(f"[警告] 第 {retry+1} 次解析该页失败，可能遇到盾刷新或超时，正在重试...")
                                list_page.wait_for_timeout(3000)
                            else:
                                self.log(f"[错误] 多次重试均失败，跳过该页: {e}")
                                video_links = []
                                next_page_href = None
                    
                    if not video_links and not next_page_href:
                        self.log("[信息] 未能在该页找到影片或已达末尾，扫描结束。")
                        break
                        
                    for link_path in video_links:
                        v_url = base_url + link_path
                        if v_url not in all_video_urls:
                            all_video_urls.append(v_url)
                            
                    # 寻找下一页
                    next_page_href = list_page.evaluate('''() => {
                        let nextBtn = document.querySelector('a[rel="next"]') || document.querySelector('.pagination-next') || document.querySelector('.pagination a.next');
                        return nextBtn ? nextBtn.getAttribute('href') : null;
                    }''')
                        
                    if next_page_href:
                        current_list_url = urllib.parse.urljoin(base_url, next_page_href)
                        page_num += 1
                    else:
                        break
                        
                # --- 统计过滤 ---
                urls_to_download = []
                for url in all_video_urls:
                    if url not in self.history:
                        urls_to_download.append(url)
                        
                total_found = len(all_video_urls)
                skipped = total_found - len(urls_to_download)
                to_download = len(urls_to_download)
                
                self.log("="*40)
                self.log(f">>> [阶段二] 扫描完毕！开始执行精准下载。")
                self.log(f"📊 [统计] 整个系列共发现 {total_found} 部影片。")
                if skipped > 0:
                    self.log(f"♻️  [跳过] 其中 {skipped} 部已被记录在历史中，自动跳过。")
                self.log(f"⬇️  [任务] 本次实际需要下载 {to_download} 部。")
                self.log("="*40)
                
                # --- 阶段二：精准抓取 ---
                self.progress['maximum'] = to_download if to_download > 0 else 1
                self.progress['value'] = 0
                
                for index, video_url in enumerate(urls_to_download):
                    self.progress['value'] = index
                    self.progress.update()
                    self.process_video_page(video_page, video_url, save_dir)
                    
                self.progress['value'] = to_download if to_download > 0 else 1
                
                browser.close()
                self.log("="*40)
                
                if self.failed_urls:
                    failed_file_path = os.path.join(save_dir, "_失败清单.txt")
                    with open(failed_file_path, "w", encoding="utf-8") as f:
                        for f_url in self.failed_urls:
                            f.write(f_url + "\n")
                    self.log(f"[提示] 有 {len(self.failed_urls)} 个链接抓取失败，已记录到 _失败清单.txt")
                    
                self.log("所有任务执行完成！")
        except Exception as e:
            self.log(f"[致命错误] 抓取线程异常: {e}")
        finally:
            self.is_scraping = False
            self.start_btn.config(state="normal")
            
    def process_video_page(self, page, video_url, save_dir):
        try:
            self.log(f"  > 正在极速访问: {video_url}")
            page.goto(video_url, timeout=60000, wait_until="domcontentloaded")
            
            # 使用智能等待代替强制休眠，如果网页秒开就无需等待 2000 毫秒
            try:
                page.wait_for_selector('a[href^="magnet:"]', timeout=3000)
            except:
                pass # 可能是没有磁力的页面，跳过等待
            
            # Extract magnet info
            # Magnets usually look like magnet:?xt=... 
            # We need both the link and the size text to compare
            # On javdb, magnet rows usually contain the magnet link and a size span
            
            magnets_data = page.evaluate('''() => {
                let results = [];
                // Find all magnet links
                let magnetLinks = Array.from(document.querySelectorAll('a[href^="magnet:"]'));
                for (let a of magnetLinks) {
                    let href = a.getAttribute('href');
                    
                    // Try to find the associated size. Usually it's in the same row or a sibling element
                    // This logic depends heavily on the DOM structure.
                    // Common javdb structure: <div class="item"> ... <span class="meta">... 2.5GB ...</span> <a href="magnet...">
                    // Or we just search the parent element's text content for GB/MB
                    let parent = a.closest('.item') || a.parentElement.parentElement;
                    let sizeText = parent ? parent.innerText : "";
                    
                    results.push({
                        href: href,
                        textInfo: sizeText
                    });
                }
                return results;
            }''')
            
            if not magnets_data:
                self.log(f"    [警告] 该影片页面未找到任何磁力链接。")
                self.failed_urls.append(video_url)
                return
                
            largest_magnet = None
            max_size_bytes = -1
            
            for item in magnets_data:
                href = item['href']
                text_info = item['textInfo']
                
                # Extract size from text (e.g., 2.34GB, 800MB)
                size_match = re.search(r'([0-9\.]+)\s*(GB|MB|KB)', text_info, re.IGNORECASE)
                size_bytes = 0
                if size_match:
                    size_val = float(size_match.group(1))
                    unit = size_match.group(2).upper()
                    if unit == 'GB':
                        size_bytes = size_val * 1024 * 1024 * 1024
                    elif unit == 'MB':
                        size_bytes = size_val * 1024 * 1024
                    elif unit == 'KB':
                        size_bytes = size_val * 1024
                
                if size_bytes > max_size_bytes:
                    max_size_bytes = size_bytes
                    largest_magnet = href
                    
            if largest_magnet:
                # 智能识别番号和片名
                title = page.title()
                clean_title = title.split('|')[0].strip() if '|' in title else title.strip()
                
                # JAVDB 标题通常为 "[SSNI-123] 影片名称" 或 "SSNI-123 影片名称"
                match = re.match(r'^\[?([a-zA-Z0-9\-]+)\]?\s+(.*)$', clean_title)
                if match:
                    vid_id = match.group(1).upper()
                    vid_name = match.group(2).strip()
                    file_name = f"{vid_id} - {vid_name}"
                else:
                    vid_id = "未知番号"
                    vid_name = clean_title
                    file_name = clean_title
                    
                # Clean file name
                safe_file_name = "".join([c for c in file_name if c.isalpha() or c.isdigit() or c in ' -_[]()']).rstrip()
                if not safe_file_name:
                    safe_file_name = video_url.split('/')[-1]
                    
                file_path = os.path.join(save_dir, f"{safe_file_name}.txt")
                
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(largest_magnet)
                    
                # 写入历史记录，用于去重
                with open(self.history_file, "a", encoding="utf-8") as f:
                    f.write(video_url + "\n")
                self.history.add(video_url)
                
                # 追加到 CSV 汇总表
                size_gb = max_size_bytes / (1024**3)
                with open(self.csv_file, "a", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow([vid_id, vid_name, f"{size_gb:.2f}", largest_magnet, video_url])
                    
                self.log(f"    [成功] 已保存: {safe_file_name} (约 {size_gb:.2f} GB)")
            else:
                 self.log(f"    [警告] 无法识别有效大小或未找到磁力。")
                 self.failed_urls.append(video_url)

        except Exception as e:
             self.log(f"    [错误] 处理 {video_url} 时出错: {e}")
             self.failed_urls.append(video_url)

if __name__ == "__main__":
    root = tk.Tk()
    app = JavdbScraperApp(root)
    root.mainloop()
