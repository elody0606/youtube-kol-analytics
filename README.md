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


## Streamlit Community Cloud 部署（无需公司电脑安装 Python）

1. 确认云端适配 PR 已合并到 main；也可以先选择 PR 分支试部署。
2. 打开 https://share.streamlit.io/ ，登录并连接 GitHub。私有仓库需授权 Community Cloud 访问该仓库；若列表里找不到，检查 GitHub 账号与私有仓库授权。
3. 点击 **Create app / Deploy an app**，选择从现有 GitHub 仓库部署。
4. Repository 填 `elody0606/youtube-kol-analytics`；Branch 填 `main`（PR未合并时填 `codex/streamlit-cloud`）；Main file path 填 `app.py`。可自定义应用网址。
5. 打开 **Advanced settings**，Python 选择 **3.12**。在 **Secrets** 中填写以下 TOML（仅将占位内容替换为自己的密钥，保留英文双引号）：

```toml
YOUTUBE_API_KEY = "在Streamlit网页私下填写真实密钥"
```

6. 点击 **Save**，再点击 **Deploy**，等待依赖安装和启动。不要将真实 Secrets 粘贴到 GitHub 文件、Issue、PR 或聊天。
7. 首次打开勾选「演示模式」，点击开始采集，检查排名及下载。确认后取消演示，用一个关键词、少量视频和频道做首次真实采集。真实采集会消耗你所配置项目的API配额。
8. 后续更换密钥：应用的 **Settings → Secrets** 中修改并保存，按页面提示重启应用。无需修改代码。

密钥读取优先级：Streamlit Secrets → 系统环境变量 → 项目根目录 `.env`。没有Secrets文件时本地仍正常运行。未配置密钥也能运行演示；只有真实采集会提示配置。`.streamlit/secrets.toml` 已加入Git忽略规则。

requirements.txt 可用于Cloud Linux环境，现有依赖均无需额外系统软件，Excel在内存生成，无本机路径或数据库依赖。保留原版本范围，没有新增依赖。Python 3.12时不安装只针对旧版Mac Python的urllib3<2条件依赖。

云端访问控制请使用Community Cloud的分享/可见性设置，按团队需求限制访问。本工具没有额外登录模块；能够使用应用的人可触发调用同一项目配额。会话数据不会作为长期存储，重启/休眠后应重新采集，请及时下载Excel。不要依赖本地 `.env` 被上传到云端。密钥若限制为本机IP，可能无法从云端使用，请在Google Cloud核对限制；仍应将API范围限定为YouTube Data API v3。

官方文档：[部署](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)、[Secrets管理](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)。开发离线测试在Mac执行，Cloud Linux/Python 3.12的最终启动需部署后检查。


## 共享访问密码（公开网页、小范围使用）

在 Streamlit Community Cloud 应用 **Settings → Secrets**（首次部署为 **Advanced settings → Secrets**）同时配置两个顶层值：

```toml
APP_PASSWORD = "替换成自己设置的长且不易猜测的共享密码"
YOUTUBE_API_KEY = "替换成自己的YouTube密钥"
```

保存，按Cloud提示重启/刷新。不要把真实密码或密钥提交到仓库、PR、Issue或聊天。APP_PASSWORD必须是非空字符串，未配置时应用拒绝进入，不会退回无密码访问。

本地运行也需要配置访问密码：在项目中建立 `.streamlit/secrets.toml`，写入APP_PASSWORD（已由.gitignore排除）。YouTube密钥仍可放在原有.env中；其读取优先级不变。APP_PASSWORD只从Streamlit Secrets读取，不从.env读取。

打开网页先输入隐藏显示的访问密码。验证通过前没有搜索、历史结果或导出界面，也不会读取YouTube密钥或调用API。成功后仅在当前Streamlit会话中保存已验证状态，输入的密码从会话控件状态移除，使用hmac.compare_digest比较UTF-8字节。新会话需重新输入密码。更换共享密码后应重启应用，使已有会话重新验证。

这是一人维护、少数同事共享的轻量密码门禁，没有数据库、个人账号、登录审计或自动限流。请私下发送共享密码，并避免在公共电脑保留已登录网页。通过验证的用户共用同一YouTube配额。部署后先验证错误密码无法进入，再用正确密码进入演示模式检查下载，不消耗API配额。


## 新视频监测（独立用途，无KOL评分）

密码验证成功后，在侧栏「功能模式」选择「新视频监测」。原「KOL Analytics」及其评分公式保持不变。新模式用于宣传物料发布后发现Reaction、介绍、讨论和转载视频，不设置订阅、播放量或频道数量门槛，不调用KOL评分。

1. 设置开始与结束日期，均为 **UTC**，包含首尾两天。例如1月1日至1月2日会请求 `publishedAfter=2026-01-01T00:00:00Z`、`publishedBefore=2026-01-03T00:00:00Z`。API阶段限定时间，详情阶段再次以开始时刻≤发布时间<结束次日零点校验，并排除未来首映。
2. 多行输入关键词，默认带引号精确短语 `"City Masterplan"` 和 `"城市蓝图"`；最多20词。去掉空行和仅大小写/空格差异的重复词。不限制国家或语言，相关性规则由独立的过滤模式决定，默认保留City Masterplan专属规则，仍建议人工复核。
3. 在排除框输入确认的官方YouTube Channel ID，每行一个。不会凭显示名称猜测官方身份；空框表示不排除任何频道。
4. 每词结果上限为1–500，每页最多50条，自动跟随分页到上限或无下一页。达到上限仍有下一页会提示；数量指API原始结果，去重和过滤后可能更少。不会因频道数量而停止，已返回视频均逐条处理。
5. 表格以视频为单位，多个关键词命中的同一videoId合并并保留全部匹配词，默认最新在前，可切换排序。点击「导出视频 Excel」下载 `Latest Videos` 工作表（统一最新在前，含可点击链接）。缺失统计为N/A，真实0保留；标题不会作为Excel公式执行。
6. 每次点击搜索会重新请求API。普通排序与下载不重复搜索，结果只存当前会话，及时下载；不新增数据库。独立会话字段不覆盖原KOL结果。

实际请求数包含客户端重试。界面显示搜索页计划、实际调用数与旧口径保守预算（搜索100单位/次、读取1单位/次）；若项目使用独立Search Queries桶，可参考实际搜索请求数，余额以Google Cloud控制台为准。视频详情每批最多50条，已成功读取的重复videoId不会再次请求详情。请求失败/配额不足时保留本次此前已获取的视频并显示提示；缺失详情的视频不伪造统计。搜索受API索引、关键词和上限限制，不代表全网完整数据。

沿用现有APP_PASSWORD和YOUTUBE_API_KEY配置，无新Secrets、依赖、数据库或后台任务。开发仅执行Mock离线测试，没有真实API调用，也未部署线上。更新代码须经PR确认。

### 已知视频漏收诊断

「新视频监测」中展开「已知视频 URL / ID 搜索诊断」，输入watch/shorts/live/embed/youtu.be链接或11位ID，选择UTC日期、关键词、官方排除ID和每词搜索上限，点击明确标注消耗配额的诊断按钮。

先通过videos.list独立读取实际标题、频道ID/名称、UTC发布时间与privacyStatus；再使用与监测相同的时间参数、排序和分页上限执行search.list，对比目标ID是否返回。显示每词返回数、页数、分页截断、请求失败，以及日期不符/官方ID排除等确定的规则命中。没有查到详情时，不猜测是私密、删除还是不存在。未命中关键词的字面提示不等于YouTube搜索原因；API未返回且有分页截断时只能提示可能在后页，不能声称已确定根因。

诊断详情与正常发现列表完全分离，不会把已知视频手动补入搜索结果或Excel，也不修改原视频结果、评分或Secrets。诊断按钮额外消耗1次详情及按页数计算的搜索请求；不会后台自动执行。开发阶段仅Mock测试，用户提供的已知URL仅用于解析测试，尚未调用API验证该真实视频的元数据或可搜索性。


### 新视频结果表展示与导出

主表固定前五列：发布时间（UTC）、播放量、频道名称、视频标题、视频链接；默认最新在前，可选播放量最高在前（缺失播放量置后）或最早在前。发布时间显示到分钟，播放量用千分位；原始秒级时间与数值未改。频道名称、视频标题和视频链接均可点击，文本按字面转义，不执行HTML。为支持每行真实名称作为链接，主表使用可横向滚动的链接表格，使用表格上方排序选项切换顺序。

匹配关键词、点赞数、评论数及其他辅助字段仍保留。videoId不在主表显示，但继续用于内部去重和诊断。Excel前五列顺序相同，按当前排序导出，日期为UTC的Excel日期值（显示到分钟）、播放量为数值且带千分位格式；频道名/标题/链接可点击，视频ID保留在末列以便核对。此次只调整展示与导出，不改变搜索、日期筛选、评分、API请求或配额计算。


### City Masterplan 专属相关性过滤

默认关键词为带双引号的 `"City Masterplan"`、`"城市蓝图"`，原样传入API；用户仍可调整关键词。选择默认专属模式时，无论搜索词如何填写，详情结果均要求标题或简介明确提及完整英文或中文游戏名，兼容大小写、Unicode全角、空格/常见标点、中文繁体。仅有City、Masterplan、city builder、Cities: Skylines等不算相关。标题明确为现实规划/房地产且没有游戏语境的同名内容也会过滤；比较两款游戏但明确提及City Masterplan的视频可保留。此规则是可解释的文本判断，不是语义模型，存在误判可能。

界面显示「相关性过滤」唯一视频数量，展开「相关性过滤明细」可查视频ID、标题、原因、命中字段；这些记录只用于排查，不进入主表或Excel。详情读取成功的重复视频仅判断一次，匹配关键词仍按原流程合并。不增加API请求，不修改日期边界、分页、排序、格式、评分或Secrets。

已知URL/ID诊断始终独立查询，显示同一套相关性结果，即使不相关也继续显示元数据与搜索返回情况，不会手动插入正常结果。没有按作者或特定视频ID放行的例外。部署更新后请重新执行搜索，以免继续查看旧会话中的未过滤结果。开发仅Mock离线测试，未调用真实API。


### 可选相关性过滤模式

「新视频监测」提供三种模式，搜索与已知视频诊断共用当前模式：

- **City Masterplan 专属过滤（默认）**：完整保留上述名称、繁体及现实规划语境排除逻辑。
- **自定义游戏名称过滤**：每行输入一个游戏名称或别名。标题或简介经现有文本标准化（Unicode全角、大小写、零宽字符、标点及空格）后，包含任一名称即可保留；不额外套用City Masterplan专属语境或繁体规则。空白或仅标点的名称无效，没有有效名称时禁止检索与诊断。
- **关闭相关性过滤**：不判断游戏名称或游戏语境，仍保留日期、公开状态、官方频道ID排除、分页上限及视频ID去重。

搜索关键词仅决定传给YouTube的API查询，不会自动成为过滤名称，过滤名称也不会加入搜索词。例如检索Citystate Metropolis时，可将搜索词设为 `"Citystate Metropolis"`，选择自定义模式并填写 `Citystate Metropolis` 及需要的其他别名；也可以关闭相关性过滤后人工检查。

过滤统计和已知视频诊断保存执行时的模式与标准化名称；过滤明细显示对应原因。切换模式不会重新请求API或改变上次结果，需主动再次搜索或诊断。页面底部说明对应当前选项，上次结果仍以其保存的执行模式为准。关闭模式显示通过仅表示未执行名称过滤，不代表已确认视频相关。

本次验证使用离线模拟API响应：Citystate Metropolis多模式、名称标准化、查询独立性、过滤统计、诊断一致性、无效配置、界面切换、排序无额外请求及原有City Masterplan回归；未使用真实API Key或真实API检索。
