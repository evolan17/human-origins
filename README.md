# human-origins

人间来处　·　与过去的人相遇，理解今天的世界。

初始馆藏包括 25 位人物、83 个阶段、60 份作品和文献（含补读）、198 条附证据的主张。[新增十篇作品](docs/p0.md)的引文均可回到对应文库版本。提供[印刷术与知识传播](http://localhost:8080/origins/printing)、[北宋笔下的山水](http://localhost:8080/origins/landscapes)、[书信与墓志中的故人](http://localhost:8080/origins/letters)、[明代北防与用人](http://localhost:8080/origins/frontier)四个专题。所有馆藏数据由 PostgreSQL 提供。人物台词为 AI 模拟，事实与引文可回查原文。

## 新功能入口

前往[历代分卷](http://localhost:8080/volumes)、[明史大事年表](http://localhost:8080/volumes/ming)、[十六帝世系](http://localhost:8080/ming/lineage)、[郑和航路](http://localhost:8080/ming/atlas)、[个人研读](http://localhost:8080/me)或[分卷工作台](http://localhost:8080/admin/studio)。本次升级的权限、可选登录方式、订阅、备份与测试记录见[分卷与研读验收说明](docs/volumes-and-study.md)。

本轮新增的对话边界处理、知识图谱、行程回放、译文、音色、积分、支付及运维工具，详见[使用与验收说明](docs/dialogue-and-services.md)。已有会话固定原档案版本。要体验新版达尔文，可在[人物档案](http://localhost:8080/people/charles-darwin)选择 1859 年并新建会话。

| 入口 | 操作 |
| --- | --- |
| [首页](http://localhost:8080/) | 点击“赏画”查看山水全景。用箭头或滑动浏览人物，点击肖像查看档案，点击对话图标选择人生阶段。 |
| [采集与导入](http://localhost:8080/admin/intake) | 管理员批量导入、PDF 解析、图片识别、文库采集、AI 摘录和人工校订。详见[操作说明](docs/p0.md) |
| [明史卷](http://localhost:8080/ming) | 选择明代人物，对读传记与出处，在三个人生阶段发起对话。[肖像上传、版本升级与列传依据](docs/ming.md) |
| [证据检索](http://localhost:8080/explore) | 试试“谁认为学习需要有人教导”或 evolution。检索结果附原文与出处 |
| [人物关系和图谱](http://localhost:8080/explore/relations) | 查看已发布专题的人物关联，按人物、作品、主张筛查证据 |
| [作品馆](http://localhost:8080/explore/works) | 按题名、作者、原文和人物搜索，按时期筛选，进入作品核对版本 |
| [万物溯源](http://localhost:8080/origins) | 输入任意主题，在馆藏范围内匹配人物、作品及原文 |
| [全球时间轴](http://localhost:8080/explore/timeline) | 限定起止年份，任选一至两个人物对读。未定年事件在无年份筛选时单列 |
| [历史地图](http://localhost:8080/explore/atlas) | 选择标记和缩放级别，核对地点依据，播放达尔文航程 |
| [我的馆藏](http://localhost:8080/me) | 每日签到、积分兑换、会员研读笔记和历史对话 |
| [跨时空圆桌](http://localhost:8080/explore/roundtable) | 登录后邀请 2 至 4 位不同人物，各选人生阶段。可停止、恢复、删除 |

右上角 EN 开启英文辅助阅读，偏好保存在本机。核心导航、部分界面及 151 条初始主张提供英文释义，原文及人物台词保留原语言。对话和圆桌提供语音输入，听写完成后可编辑再发送。对话、圆桌和作品原文支持按段朗读。功能依赖浏览器语音服务、语言包和麦克风权限，建议使用 localhost 或 HTTPS。浏览器可能将声音送往它的识别服务，开启听写前会提示确认。

升级已有部署时保留原来的 .env 和数据卷，在根目录执行下方启动命令。API 启动时自动应用迁移至 008，补充新档案、索引、地图及释义。圆桌使用现有 worker，每轮每位参与者分别触发一次生成。关闭页面后不自动递交下一席，已提交的请求仍可能计费。重新打开历史圆桌可继续。

## 本地启动

使用 Linux 容器模式的 Docker Desktop 或 Docker Engine 和 Compose v2.24.4 及以上版本。根目录运行以下 PowerShell 命令。首次构建需要联网，已有 `.env` 时保留原文件。

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
```

浏览器请使用 [首页](http://localhost:8080/)、[人物馆](http://localhost:8080/people)、[印刷专题](http://localhost:8080/origins/printing)、[编研台](http://localhost:8080/admin/)。[就绪检查](http://localhost:8080/api/v1/health/ready) 和 [OpenAPI](http://localhost:8080/api/v1/openapi.json) 走同一网关。默认 Origin 是 `http://localhost:8080`，改用 IP 或其他域名时要同步修改 APP_ORIGIN 并重建服务。

Nginx 只绑定 127.0.0.1。管理端编译后由 Nginx 直接托管。Web、API、agent-worker、outbox-relay、PostgreSQL、RabbitMQ、Redis 和本地识别服务 在 Compose 内网通信。示例数据库与队列口令只供本机开发。生产环境需自行部署 TLS、设置 APP_ENV=production、匹配的 HTTPS Origin 和独立强口令。连接串中的用户名和口令使用 URL 安全字符。不要将 .env、会话信息、完整 Compose 展开配置或密钥提交到仓库。

首次构建还需下载 pgvector 源码、Poppler、Tesseract 语言包和本地中文模型。Compose 在原 PostgreSQL 18.4 Alpine 基础上安装 pgvector 并保留原数据卷，无需新的 API Key。自管 PostgreSQL 需要先安装 pgvector 并允许迁移角色创建 vector 扩展。识别服务使用独立容器和内部网络，不映射宿主端口。首次接入前可参考[版本与资源说明](docs/p0.md)。

### 创建管理员

```powershell
docker compose exec api python -m app.bootstrap
```

交互输入一个未注册的邮箱和 10–128 位密码。公开注册只能创建普通用户，命令也不会提升已有账号。自动化环境可从秘密管理器设置宿主进程的 ADMIN_EMAIL 和 ADMIN_PASSWORD，然后执行 `docker compose exec -T -e ADMIN_EMAIL -e ADMIN_PASSWORD api python -m app.bootstrap`。默认 Compose 不会把这两个变量注入常驻服务。

登录编研台，先在「史料库」录入已核对的文献、授权和原文片段。修订生成独立版本。再到「人物与证据」新增或编修人物，设定年份或事件阶段。在「新增主张」中关联支持或反驳片段、填时间轴和检索词。可供人物表达的内容还需填写经审核的可知表述与完整的事件及可知年份区间，或与阶段一致的事件标识。「预览与发布」审核后生效。修改主张或原文时请人工复核简传、关键词、时间和专题关系。撤回文献会立即隔离依赖它的公开版本和历史回复，重新发布前需修正相关证据。

### 专题和运营

在[专题管理](http://localhost:8080/admin/topics)中编排专题。选择已核实的主张，从正文摘取连续文字作为节点。若节点确实是另一位馆藏人物，可手动关联同名人物。请在预览中逐条核对原文、身份和语境，再保存草稿、发布。修改草稿不会覆盖已发布内容。上游人物换版或证据失效时整个专题隐藏，重新关联并发布后恢复。印刷专题使用已有工序关系，单独维护。

在[运营与模型](http://localhost:8080/admin/operations)可按邮箱查询和停用普通用户，停用会撤销全部登录，重新启用后需再次登录。管理员账号禁止通过此入口停用。运营动作写入审核日志。

### 模型与对话

在根目录 .env 设置以下变量。无密钥时仍可注册、管理资料、浏览和创建会话，发送问题会明确提示模型未配置。

| 服务端变量 | 配置 |
| --- | --- |
| LLM_PROVIDER | `openai-compatible`，本轮仅实现此协议 |
| LLM_BASE_URL | 供应商的 API 根地址，默认 `https://api.openai.com/v1`，程序会拼接 `/chat/completions` |
| LLM_API_KEY | 供应商发放的密钥，只注入 worker |
| LLM_MODEL | 所选供应商支持的确切模型名称，无内置默认模型 |
| LLM_ALLOWED_MODELS | 可选，同一供应商及密钥可用的其他模型名，以英文逗号分隔。默认只允许 LLM_MODEL |
| LLM_TIMEOUT_SECONDS | 每次运行总超时，默认 60 秒 |
| LLM_MAX_OUTPUT_TOKENS | 单次运行含格式重试和故障切换的总输出预算，默认 1200 |
| LLM_SECONDARY_BASE_URL、LLM_SECONDARY_MODEL、LLM_SECONDARY_API_KEY | 可选，备用 OpenAI 兼容供应商，备选由后台手动启用 |

供应商需支持 Bearer 鉴权、Chat Completions、max_tokens、SSE 流式输出及按提示产生 JSONL。供应商会收到用户问题、最近最多 16 条已完成历史消息中的用户和人物内容与检索证据。使用前应确认资料许可和供应商隐私条款。密钥只填在 LLM_API_KEY，不能填入模型名称或示例文件。

后台只允许在部署配置范围内选择模型和下调超时与输出预算。配置按默认模型名保存，新请求使用当时的配置快照。输入和输出单价均按人民币元 / 百万 Token 填写，二者均可留空。切换模型时重新填写单价。后台统计保留会话中的已结束运行，删除会话也会删除对应统计。费用仅估算用量完整且已填单价的运行，未区分缓存命中或折扣。缺失用量和未计价均单独标示。

仅重载配置时执行第一条命令。第二条命令会实际调用付费模型，请按需运行。

```powershell
docker compose up -d --wait --force-recreate api agent-worker outbox-relay
docker compose exec -T agent-worker python -m app.smoke
```

烟测会在本地注册随机测试账号，通过网关在苏轼 1083 年会话中付费调用两轮，检查运行状态、降级标记和引用，输出 run ID、耗时及块类型。无配置则报告 BLOCKED，退出码非零。不会自动启用测试供应商。人工复核可从档案选阶段进入对话，再从「我的馆藏」恢复或删除记录。

### 数据和停止

API 启动时自动迁移并补充缺失种子。原始目录版达尔文在满足[换版条件](docs/dialogue-and-services.md)时会保留原版并新增正文版。符合[补读条件](docs/volumes-and-study.md)的原始种子会新建档案版本。以下命令也可单独执行。停止命令保留数据库卷。

```powershell
docker compose exec -T api alembic upgrade head
docker compose exec -T api alembic check
docker compose exec -T api python -m app.seed
docker compose logs --tail 50 api agent-worker outbox-relay
docker compose down
```

## 构建和测试

在已启动的本地 Compose 上执行后端检查。pytest 使用临时新库和独立任务队列，退出时只清理本轮临时库。测试供应商在测试进程内监听回环端口，不发起付费调用。

```powershell
docker compose exec -T api ruff check app workers migrations tests
docker compose exec -T api ruff format --check app workers migrations tests
docker compose exec -T api pytest -q
```

宿主机准备 Node.js 24 和 pnpm 11.25.0。依赖版本分别锁在 pnpm-lock.yaml 和 backend/uv.lock。

```powershell
pnpm install --frozen-lockfile
pnpm exec playwright install chromium --only-shell
pnpm lint
pnpm check
pnpm test
pnpm build
pnpm acceptance
```

`pnpm acceptance` 用独立 Compose 项目 origins-qa 和端口 18080 在本地运行完整浏览器验收，临时创建随机管理员和测试数据，结束后停止该测试栈，保留独立数据卷。请为此脚本保留该项目名和端口。需要验证默认无密钥提示时，另在未配置模型的 8080 栈执行 `pnpm e2e`，会创建测试用户与会话。该命令不适用于已配置付费模型的环境。

修改契约后在仓库根目录重新生成。使用 uv 0.11.2 和 Python 3.14，生成无需连接数据库。

```powershell
uv sync --directory backend --frozen
uv run --directory backend --frozen python -m app.main
pnpm generate
```

## 代码和证据

- `apps/web` 用 Next.js App Router、Tailwind CSS、shadcn/ui 风格的本地 Button、TanStack Query 和 Zustand，`apps/admin` 用 Vite、React Router 和 Ant Design。
- `backend/app` 包含鉴权、版本审核、检索、模型适配、会话及 WebSocket。迁移见 `backend/migrations/versions`。原文定位和取得日期见 `seed/archives.json`、`seed/collection.json` 和 `seed/essays.json`，导入逻辑见 `backend/app/seed.py`。
- `contracts` 与 `packages` 存放导出的 OpenAPI、双向事件 Schema、生成类型和原生 WebSocket 客户端。写操作先请求 GET /api/v1/auth/me，再携带同源 Cookie、Origin 和 X-CSRF-Token。WebSocket 地址为 `ws://localhost:8080/api/v1/realtime`。
- 会话固定在创建时的档案和阶段。请求按会话与 request_id 去重，消息、run、outbox 原子写入。投递允许重复，worker 以数据库锁和状态条件领取并终结。Redis Streams 每个 run 最多 128 个事件，保留一小时。客户端按序重放，事件缺失时读 GET /api/v1/runs/{id} 及消息快照。取消期间会检查状态并关闭本地模型流，供应商侧可能仍有计费。
- [本次馆藏与圆桌验收](docs/library.md) · [MVP 验收记录](docs/mvp/acceptance.md) · [早期增量验收](docs/increment.md) · [最小评测集](evaluations/cases.json) · [夜游馆插画与字体](docs/mvp/night-art.md) · [初版插画](docs/mvp/art.md)
