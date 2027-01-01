# 分卷与研读功能验收记录

## 本地升级

已有 `.env` 时保留原文件。下面的命令在项目根目录执行。已有库先启动 PostgreSQL，再做一次可恢复的备份。备份脚本只依赖宿主机 Python 标准库、Docker 和 Compose。

```powershell
docker compose up -d --wait postgres
python infra/backup.py
docker compose up --build -d --wait
docker compose exec -T api alembic check
docker compose ps
```

新安装直接参考 [README](../README.md)。本次包含迁移 `009`（个人研读）、`010`（支付核对）和 `011`（登录绑定）。常规代码更新只需执行 `docker compose up --build -d --wait`。API 启动时执行迁移和幂等种子。不要为了刷新数据删除数据卷。

## 核对入口与范围

| 序号 | 入口 | 可验证行为 |
| --- | --- | --- |
| 1 | [达尔文](http://localhost:8080/people/charles-darwin) | 选择 1859 年发起新会话。先问身后的影响，再问当时的观点。人物可以反问超出年代的问题，不能把后世信息作为本人经历。普通问答允许模型从可知主张中选择至多三条、排序并写简短过渡或追问，服务端校验证据编号和文字边界。 |
| 2 | [人物馆](http://localhost:8080/people) | 在 25 人的原始种子上新增 47 条主张与补读原文，原有十位人物各增加一个场景。初始公开馆藏为 83 个阶段、198 条主张、139 个时间轴条目、60 份作品与文献条目（含 25 份补读）。这是选段馆藏，未覆盖每人的全部生平。 |
| 3 | [明史卷](http://localhost:8080/ming) | [帝王世系](http://localhost:8080/ming/lineage)列出十六帝及十七段年号。按[故宫博物院宫廷世系](https://www.dpm.org.cn/court/lineages.html)标明纪年口径，并附人物传记链接。世系条目不自动生成可对话角色。 |
| 4 | [历代分卷](http://localhost:8080/volumes) | [明史大事年表](http://localhost:8080/volumes/ming)收录 1368 至 1644 年间 32 条事件。可筛选主题，检索年份、人物和事件，打开出处。其他时期按在架人物分组，专门的事件年表需编研后发布。外部史料资源是查阅入口。 |
| 5 | [地图与航路](http://localhost:8080/ming/atlas) | 全馆 9 个有证据点位。达尔文与郑和共两条行程。郑和首航 9 站据[水运科学研究机构资料](https://www.wti.ac.cn/wti/zhls/7351.jhtml)标示顺序，未推算抵达日期或实际航迹。底图使用现代轮廓，另附[约 1580 年疆域对照图](https://commons.wikimedia.org/wiki/File:Ming_Empire_cca_1580_(zh-hant).svg)。[人物关系](http://localhost:8080/explore/relations)增加张居正与戚继光的史料关联。 |
| 6 | [分卷工作台](http://localhost:8080/admin/studio) | 管理员可为普通账号授予分卷编研权限。角色变化后需重新登录。编研员可录入分卷、事件、点位与路线并提交，管理员可退回、发布、下架分卷年表。人物管理提供版本对读、恢复为草稿。素材库展示已上传且被版本引用的肖像。批量编传每次至多 8 位已发布人物，模型只挑选已有核准主张，已有草稿跳过，生成后需复核。 |
| 7 | [账号](http://localhost:8080/auth)与[我的馆藏](http://localhost:8080/me) | 修改密码、邮箱验证和找回、可选手机与微信绑定、注销、阅读足迹、读完标记、新版提示。单人对话可导出带引文的文本，分享前要求确认。注销需输入密码，编研账号须先移交权限，有未结束订阅或运行中的对话时会拦截。注销会删除个人内容，保留去标识化的内部账号和必要的账务关联。 |
| 8 | 对话侧栏与个人研读 | 自愿填写最多 300 字偏好。仅在同一账号、同一档案版本与阶段的普通单人问答中发送给模型，可编辑或忘记。不会从聊天自动提取个人信息。忘记只影响后续请求。推荐使用已读、收藏和对话人物，按已发布专题、相同身份或时代选取最多三人，并显示理由。 |
| 9 | 我的馆藏、编研台支付核对、备份工具 | 单次会员、自动续订、托管订阅管理、Stripe 已入账订单核对与退款状态同步。可定时快照并演练还原。 |

旧会话固定原版本。符合条件的原始种子会复制生成补读版本。程序校验当前状态、版本、原始资料摘要和既往升级记录，跳过已有草稿、下架、撤回或另行编研的版本。发布人物新版时，只有内容和证据都相同的主张才能自动重连到地图和专题。旧对话引文不迁移。

资料条目及出处见 [补读](../seed/readings.json)、[帝王世系](../seed/throne.json)、[事件](../seed/volumes.json) 和 [航路](../seed/maritime.json)。补读的作者、版本、许可和文献网址继承原出处，按独立条目保留原文。链接未作永久可用承诺。

## 可选外部服务

所有变量均设置在项目根目录的 `.env`，示例见 [.env.example](../.env.example)。修改后重新执行 Compose 更新命令。没有配置的功能不会在页面显示可用入口。模型配置与低成本验证见 [README 模型与对话](../README.md#模型与对话)。

- 邮件使用 SMTP over TLS。填写 `SMTP_HOST`、`SMTP_PORT`（默认 465）、`SMTP_USER`、`SMTP_PASSWORD`、`SMTP_FROM`。验证与找回码有效期 10 分钟，分用途且只能消费一次。
- 手机、微信两种登录均需独立的 `IDENTITY_PEPPER`，用密码管理器生成至少 32 字符的随机值，稳定保存。更改密钥会让原有绑定无法识别。先用普通邮箱账号登录，再在账号设置中验证当前密码并绑定。没有绑定的第三方身份不能自动注册、合并账户或登录管理端。
- 手机验证通过 [Twilio Verify](https://www.twilio.com/docs/verify/api/verification) 和[验证码校验接口](https://www.twilio.com/docs/verify/api/verification-check)。填写 `TWILIO_ACCOUNT_SID`、`TWILIO_AUTH_TOKEN`、`TWILIO_VERIFY_SID`。手机号包含国际区号。请先核对目标地区的短信发送能力和费用。
- 微信使用[网站应用扫码登录](https://developers.weixin.qq.com/doc/oplatform/Website_App/WeChat_Login/Wechat_Login.html)。填写 `WECHAT_APP_ID`、`WECHAT_APP_SECRET`，将 `APP_ORIGIN` 设置为已获批的 HTTPS 站点地址。回调路径为 `/api/v1/auth/links/wechat/callback`。授权需在发起请求的浏览器中完成，状态五分钟内一次有效。
- [Stripe Checkout](https://docs.stripe.com/api/checkout/sessions/create) 需要 `STRIPE_SECRET_KEY`、`STRIPE_WEBHOOK_SECRET`、一次性价格 `STRIPE_PRICE_ID`。用测试模式先验证商品、币种和结账页。可选 `STRIPE_PAYMENT_METHODS=card,alipay,wechat_pay` 仅用于单次支付，留空使用商户账户配置，能否展示取决于商户和订单条件。
- 订阅另需配置独立循环价格 `STRIPE_SUBSCRIPTION_PRICE_ID` 并启用 [Stripe 客户门户](https://docs.stripe.com/billing/subscriptions/integrating-customer-portal) 的取消功能。当前支持单一商品、数量一、单笔支付的账单。请勿启用套餐切换、试用、按用量或多商品方案。订阅以已付账单的周期末为界，和既有时长重叠的日期不会重复累加。
- HTTPS 回调地址为 `/api/v1/payments/stripe`，订阅 `checkout.session.completed`、`checkout.session.async_payment_succeeded`、`invoice.paid`、`charge.refunded`。API 校验签名并回查支付对象。按[订阅通知](https://docs.stripe.com/billing/subscriptions/webhooks)核对订阅和账单。回跳本身不增加权益。退款由商户在 Stripe 发起，部分退款保留权益，全额退款撤销该笔尚未使用的权益。支付核对页按 50 条分页，支持逐笔复核已有支付编号的记录，不会补录从未到达的订单。早期无交易编号的记录需商户核对。

## 运维和验收

`python infra/backup.py --watch-hours 24` 会立即备份后每隔 24 小时重复一次。生产覆盖配置添加 `--production`，也可以用宿主机调度器定时调用一次性命令。快照默认保存到被 Git 和 Docker 构建排除的 `.local/backups`。每次使用 PostgreSQL 自定义归档，检查归档目录，恢复到全新随机数据库，查询迁移版本与表记录数，再清理本次临时库。失败时返回非零状态，未完成的文件保留为 .partial。需预留额外空间。备份含用户数据，文件权限、异地加密保存与保留周期由部署方管理。生产覆盖文件仍是单机配置。

- 本机从迁移 008 备份并演练还原后升级至 011。9 个 Compose 服务全部健康，Alembic 无待生成迁移。重复加载种子后，8080 网关复查上述数量，主要页面均返回 HTTP 200。
- 后端隔离 PostgreSQL 环境 47 项通过，宿主机扩缩容测试 1 项通过。前端 2 项单元测试通过，ESLint、TypeScript、Ruff 和两个前端应用生产构建通过。
- Playwright 隔离浏览器验收 26 项通过，包括达尔文的跨年代提问、停止与恢复、文献、导出、记忆、分卷、地图、工作台与多宽度页面。实际运行了数据库、队列、API、WebSocket 和浏览器。模型使用本地测试服务，邮件、短信、微信和支付采用测试替身或本地签名事件，未向真实账户发信、扣款或消耗外部模型额度。
- 生产 Compose 仅使用占位变量校验语法。外网域名、真实渠道联调、外部模型生成质量、真实交易与生产负载尚未验证。后台构建仍有大分包提示，后端测试有 Starlette 测试客户端依赖弃用提示。
