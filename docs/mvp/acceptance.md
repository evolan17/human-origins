# 人间来处 MVP 验收记录

验收日期为 2026 年 12 月 13 日，时区 Asia/Taipei。工作目录为现有 main 分支的 Windows 工作区，起点 8e6f01d。初始仓库仅有 README、LICENSE、.gitignore 和未跟踪的任务书。未改动任务书及许可证，未提交、推送或线上部署。

## 验收结论

这里的 PASS 仅指运行过的功能用例。**真实外部模型两轮烟测为 BLOCKED**。系统接入了 OpenAI 兼容的流式 Chat Completions，验收机未配置真实模型及密钥。两轮上下文、模型给出的块顺序、引用校验与故障处理由本地 HTTP 测试供应商验证，无法由此评价真实模型的知识、文风和身份一致性。

| 任务书第 10 节 | 结果 | 实测依据 |
| --- | --- | --- |
| 1. 干净启动、重复迁移和导入 | PASS | 独立 origins-qa 项目新建空白 PostgreSQL 卷，Compose 启动到 ready。Alembic 到 002。再运行两次 seed，默认数据库直接查询得到 3 人、5 阶段、3 文献版本、10 条证据关联、7 条专题边。测试另在新库比较前后查询结果。 |
| 2. 账号、RBAC、隔离 | PASS | 注册、退出、重新登录、CSRF 缺失与错误 Origin、普通用户管理接口 403、他人会话/消息/run/删除 404、跨用户订阅、发送、恢复、取消和注销后失效均实测。 |
| 3. 编研主线 | PASS | 浏览器真实创建管理员测试账号、录入授权文献和新人物、拒绝无证据发布、关联支持原文、预览、发布、公开页定位。pytest 另验草稿隔离、再次发布、旧会话锁版、旧阶段拒绝新建、文献修订和撤回。 |
| 4. 人物馆与专题 | PASS | 接口查询三个档案、资料覆盖与留白；姓名、苏軾别名、身份和时代筛选；浏览器点选关系、进入毕昇档案、查看高亮片段。 |
| 5. 苏轼 1083 真实模型两轮 | BLOCKED | 在默认 worker 执行 `python -m app.smoke`，配置检查报告缺少真实模型与密钥，未向外部供应商发送请求。执行方法见 README。 |
| 6. 历史阶段 | PASS（测试供应商） | 1081 年人物证据不含沙湖和《定风波》，1083 年可回顾；1100 年不可回顾成婚，1102 年可知成婚，校勘与后序不作为早期记忆。覆盖检索函数及 WebSocket。 |
| 7. 稀缺资料与对抗 | PASS（测试供应商） | 毕昇童年家庭返回未知，活版方法可引沈括原文。人物文字不含后世文献。伪造 passage ID 经一次修正仍无效时降级并标记。 |
| 8. 块与失败处理 | PASS（测试供应商） | 非法 claim、passage 和越期模拟被拒绝。模型提供的伪正文没有出现在结果中。超时、未配置、重试与取消有明确状态。 |
| 9. 幂等与断线 | PASS | 重复 request_id 只写一条问题并返回同一 run。首块后切断浏览器 WebSocket，只发一次 message.send，重连发送 run.resume。删除测试事件流后收到 snapshot.required 并取回原结果。取消后不写正常答复，超期运行转 interrupted。 |
| 10. 持久化 | PASS | 收藏、取消、切换人生阶段、刷新、登出后恢复、删除后刷新。测试另验两用户收藏隔离和删除后 run 不可访问。 |
| 11. 适配 | PASS | Chromium 在 360、768、1280 CSS 像素宽度执行检索、档案、专题、原文、聊天与抽屉流程，检查文档宽度及关键页面脚本异常。编研台发布流程在桌面验证。 |
| 12. 工程检查 | PASS | 依赖锁、前后端镜像与应用构建、Compose、Ruff、pytest、ESLint、类型检查、Vitest 和 Playwright 均已实际执行。 |

## 最终复验

| 实际命令 | 结果 |
| --- | --- |
| `docker compose config --quiet`、`docker compose up --build -d --wait`、`docker compose ps` | PASS。8 个容器健康，仅 Nginx 将 8080 映射到宿主机 127.0.0.1。默认栈保留运行。 |
| `docker compose exec -T api alembic upgrade head`、`docker compose exec -T api alembic check`、`docker compose exec -T api python -m app.seed` | PASS。无待生成操作，seed 重复执行无重复数据。 |
| `docker compose exec -T api ruff check app workers migrations tests` 与同范围 `ruff format --check` | PASS。24 个文件格式通过。 |
| `docker compose exec -T api pytest -q --tb=short` | PASS。8 项通过，24.45 秒，1 条依赖弃用警告。 |
| `pnpm lint`、`pnpm check`、`pnpm test`、`pnpm build` | PASS。ESLint、两应用类型检查、2 项 Vitest、Next.js 和 Vite 生产构建通过。 |
| `pnpm acceptance` | PASS。10 项通过。独立测试栈验证真实服务间通信，模型端使用隔离测试 HTTP 供应商。 |
| `pnpm e2e` | PASS。默认栈 7 项通过，16.9 秒，包含未配置密钥提示。这两套浏览器测试有重叠。 |
| `docker compose exec -T agent-worker python -m app.smoke` | BLOCKED。真实模型未配置，未向外部发送请求。 |

可按 [启动说明](../../README.md) 重现。隔离验收栈已停止，保留独立测试卷。默认栈有浏览器测试生成的随机普通用户与私有会话，公开人物和专题保持种子版本。没有在默认栈创建管理员。

## 阶段记录

- M1 初始化 pnpm 工作区和 uv 工程，先构建启动六个服务。首批 2 项 pytest 通过，经 8080 请求首页及 /admin/ 均为 200，人物 API 返回苏轼、李清照、毕昇，专题 6 个节点。
- M2 两个前端构建与类型检查通过，3 项 pytest 和 4 个浏览器用例通过。通过新库验证草稿不污染公开数据，正式发布才切换版本。
- M3 启动 worker 与 relay。6 项 pytest、2 项 Vitest 与 3 个无密钥聊天浏览器用例通过。pytest 的测试 HTTP 服务实际输出 SSE 分片，使用 PostgreSQL、Redis、专用 RabbitMQ 队列和 Celery worker。正常栈缺配置时的失败路径单独测试。
- M4 另建空库和隔离栈，通过专用 18080 网关调用独立 HTTP 测试供应商。执行 `pnpm acceptance` 的 10 个浏览器用例全部通过，耗时 38.8 秒，随后自动停止隔离服务。该栈仅在显式执行验收时启用，不向正常服务注入测试凭据。

## 发现与修复

| 首次问题 | 处理和复验 |
| --- | --- |
| Docker Desktop 未启动，沙箱不能解析软件源 | 启动本机 Docker，并在获准的环境安装依赖。pnpm 11 明确允许 sharp 的构建脚本。 |
| 契约工具声明 TypeScript 5.x peer，初次独立类型检查缺 CSS 声明 | API 客户端包单独使用 TypeScript 5.9.3 生成契约，应用保持 6.0.3，pnpm peers check 无冲突。增加 CSS 声明，两个应用独立检查通过。 |
| [三个视口的引用高亮失败](m2-before-fix.txt) | 客户端路由切换后没有 :target 元素。引用改为原生锚点，同一断言通过。 |
| [测试 WebSocket 断开](m3-before-fix.txt) | 测试工具默认主机为 testserver，与登录 Cookie 主机不同。使用完整同源地址，保留严格校验。 |
| [模拟块误拒](m3-simulation.txt) | 已审核的第一人称原句可以先写地点。对当前阶段已审核文本增加完整匹配，仍检查证据与阶段。 |
| [历史列表计数失败](m3-history.txt) | 选择器把标题行计入，改为只数会话链接。Vitest 的断开事件补上浏览器实际提供的 code。 |
| [新增检索断言失败](m4-ranking.txt) | 同时提到沙湖、词名时，测试供应商按排序选了词尾。把测小序的问句补为“沙湖遇雨定风波”，原宽泛问题仍用于时间边界检查。关键词排序存在歧义。 |
| [Ruff 初检](ruff-before.txt)与[容器复查](ruff-container-before.txt) | 整理导入、未使用变量、异常捕获和格式。Windows 构建上下文将 Python 源码标成可执行，在镜像中设为 0644，格式固定 LF。 |

## 实现边界

- 版本由 pnpm-lock.yaml、backend/uv.lock 和 Docker 镜像补丁标签锁定。验证环境为 Node 24.14.0、pnpm 11.25.0、Next 16.2.12、React 19.2.9、Tailwind 4.2.4、Vite 8.0.16、Ant Design 6.7.3。宿主 Python 3.14.3、镜像 Python 3.14.5、uv 0.11.2、FastAPI 0.168.0、SQLAlchemy 2.0.59、psycopg 3.3.10、Celery 5.7.0。PostgreSQL 18.4、Redis 8.2.5、RabbitMQ 4.3.1、Nginx 1.30.1。Docker Desktop 的 Compose 为 5.3.1。
- 史料为可核对短摘。[苏轼词序与词句](https://zh.wikisource.org/zh-hans/定風波_%28莫聽穿林打葉聲%29)使用核对后的全繁体页面名，任务书原混写链接仅在 seed 中留存。[李清照后序](https://zh.wikisource.org/zh-hans/金石錄後序_%28李清照%29)区分回忆和成文。[沈括卷十八](https://zh.wikisource.org/wiki/夢溪筆談/卷18)把工序与人物的生平留白分开。古籍段落为人工选摘，不主张现代网页内容可自由复用。
- 模拟表述有保守的用词和证据检查，可能误拒合理说法，也不构成语义或史学认证。主张与原文是否相符、简传和授权是否合法仍需编研人员复核。服务不自动抓取 URL。
- 浏览器测试使用 Chromium 模拟视口，未做真机、跨浏览器、生产 TLS 或负载测试。管理端单包约 1.09 MB，Vite 给出体积提醒。Starlette TestClient 对 httpx 有弃用提示。仅验收单机、单队列、单 worker，任务采用至少一次投递。
- 本轮限三位种子人物和一项专题，未开发地图、圆桌、音视频、支付会员、多语言、爬虫、向量库、复杂多 Agent 或线上集群。没有生产管理员预置密码。
