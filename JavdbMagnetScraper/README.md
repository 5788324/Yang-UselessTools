# Javdb Magnet Scraper (批量提取器)

这是一个用 Python + Playwright 编写的带 GUI 界面的 JavDB 磁力链接批量抓取工具。

## 🌟 特点
- **零缓存本地 Edge 接管**: 自动使用你电脑上自带的 Microsoft Edge 浏览器运行（原生走你的系统代理），无需额外安装庞大的浏览器内核缓存。
- **断点续传（智能跳过）**: 自动保存 `_抓取历史记录.txt`，中断后再次运行同一链接会瞬间跳过已下载的内容。
- **导出 Excel (CSV) 汇总表**: 提取结果不仅仅是散落的 TXT，还会自动生成一个整洁的表格，包含 `番号/ID`、`影片名`、`文件大小` 和 `磁力链接`。
- **强迫症文件命名**: 内置正则表达式，自动提取车牌号（如 SSNI-123），重命名为极其干净的 `SSNI-123 - 影片名.txt`。
- **突破防爬墙机制**: 采用多段重试和页面智能检测机制，无惧 Cloudflare 防火墙刷新。

## 🚀 如何使用
1. 下载 `JavdbMagnetScraper.exe`。
2. 双击打开，输入 Javdb 的系列/列表网址（例如 `https://javdb573.com/series/Ny3b`）。
3. 选择保存的文件夹，点击“开始提取”。
4. 程序将自动进行“**两阶段抓取**”（先全局扫描，后精准下载）。
5. 提取完毕后可点击“合并”按钮整合所有独立 TXT。

## 🛠️ 对于开发者
需要 Python 3.11+。
```bash
pip install -r requirements.txt
python scraper_app.py
```
