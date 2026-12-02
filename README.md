# Cities: Skylines YouTube KOL Analytics

通过官方 YouTube Data API v3 发现城建游戏创作者，去重频道、分析近期视频、生成可解释排名，并导出 Excel。仅包含原 KOL 功能，不包含 City Masterplan、Steam 或其他监测模块。

## Windows 首次运行

1. 从 python.org 安装 Python 3.11 或 3.12，安装时勾选 **Add Python to PATH**。
2. 下载本仓库 ZIP，解压到普通本地目录。打开解压后的文件夹（应能看到 app.py），点击资源管理器地址栏，输入 `cmd` 后回车。
3. 在打开的命令提示符中逐行执行：

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
notepad .env
```

将占位值替换成自己的 YouTube API Key，保留 `YOUTUBE_API_KEY=` 前缀，保存关闭。文件必须叫 `.env`，不能是 `.env.txt`。`copy` 仅在首次配置、尚无 `.env` 时执行，已有文件不要覆盖。

在 Google Cloud 项目中启用 YouTube Data API v3，创建密钥并将 API 限制设置为仅允许该 API。不要将真实密钥发送到聊天或提交到 GitHub。`.gitignore` 排除了 `.env`；示例文件不含真实密钥。

4. 启动：

```bat
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

打开 http://127.0.0.1:8501 。首次先勾选「演示模式」测试排名及下载，不消耗 API 配额。真实采集时取消演示，设置关键词及数量，点击「开始采集」，完成后点击「下载 Excel 数据」。

## 之后启动 / 停止

在同一项目文件夹打开 cmd，执行上面的启动命令即可，无需重新安装或复制配置。终端须保持打开，停止按 Ctrl+C。修改密钥后重启。端口占用时在启动命令后追加 `--server.port 8502`，访问对应端口。

不需要激活虚拟环境，所以也不需要修改 PowerShell 执行策略。公司电脑需要允许安装 Python、联网安装依赖以及访问 Google API；遇到公司策略限制请联系 IT，不要关闭安全设置。

macOS：创建虚拟环境使用 `python3 -m venv .venv`，安装和启动使用 `.venv/bin/python` 替代上述 Windows Python 路径。

## 数据与评分（原规则保留）

- 关键词搜索视频、提取频道ID去重，再批量获取频道和上传视频。最多分析最近20条公开视频；30天活跃度最多扫描500条上传，不完整时标注下限。
- 总分100：粉丝20、平均播放35、Cities相关性35、更新频率10。原公式见界面说明；其他城建游戏可被发现，但Cities相关性可能较低。
- 均值忽略对应缺失值；隐藏订阅数留空。互动率按播放、点赞、评论均完整的视频计算总互动/总播放。
- Excel包含 KOL Summary、Video Details，支持筛选。结果保留于网页会话，关闭/重启可能清空，请及时下载。
- 搜索受API索引、关键词及数量限制，不代表全量名单。网络失败会重试；配额错误停止请求并保留已完成频道。以Google Cloud控制台实际额度为准，先小规模运行。
- 工具不提供可靠观众地区，不根据频道地区推断受众。

## 离线检查

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试使用演示数据及Mock API，覆盖独立入口、频道去重、指标、错误重试及Excel导出，不要求真实密钥。开发验证环境为macOS，Windows命令已静态检查，尚需在Windows实机验证安装与启动。
