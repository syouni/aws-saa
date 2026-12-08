-- Add 32 scenario questions. Existing catalog rows and attempts remain unchanged.
-- Run as project owner after supabase-catalog.sql. An exact replay is a no-op.
begin;
create temporary table saa_extra_seed (items jsonb not null) on commit drop;
insert into saa_extra_seed values ($saa_extra_json$
[
{"id":"saa-v1-052","domain":1,"category":"scenario","topic":"安全 · 私网运维","prompt":"生产 EC2 无公网地址、没有 NAT。运维人员需要从控制台开终端，会话由 IAM 授权，不能给任何实例开放入站 SSH。选哪两项？","choices":["给实例配置 SSM Agent 和受管节点角色","为每个实例开放从办公网来的 22 端口","部署 Systems Manager 所需的 VPC 接口端点，并允许实例通过 HTTPS 访问端点","给实例绑定公网 EIP","使用 S3 Gateway Endpoint 代替全部 Systems Manager 端点"],"correct":[0,2],"explanation":"Session Manager 用实例上的代理建立出站连接。SSM（Systems Manager）私网访问需要相应接口端点和 HTTPS 通行；S3 网关端点不能替代会话通道。"},
{"id":"saa-v1-053","domain":1,"category":"scenario","topic":"安全 · 对象保留","prompt":"审计归档按对象版本保存 3 年。保留期限内，包括账号 root 在内都不能删除或缩短已写入对象版本的保留期。哪项合适？","choices":["版本控制 + MFA Delete","Object Lock 的 Compliance 模式","Object Lock 的 Governance 模式并限制普通用户","生命周期规则设置 3 年后过期"],"correct":[1],"explanation":"S3 Object Lock 的 Compliance（合规）模式下，保留期不能缩短，受保护版本连 root 也不能删除。Governance（治理）模式可由有绕过权限的主体越过。"},
{"id":"saa-v1-054","domain":1,"category":"scenario","topic":"安全 · 组织单点登录","prompt":"企业用一个现有身份提供商管理员工，现有 25 个 AWS 账号。不同工作组在同一账号的权限不同，需要集中管理短期控制台访问。选什么？","choices":["在每个账号复制 IAM 用户与密码","部署一个共享的管理用户，并定期轮换密码","使用 IAM Identity Center 联合现有身份源，以权限集为组分配账号访问","用 Organizations 的 SCP 给不同员工授予权限"],"correct":[2],"explanation":"IAM（Identity and Access Management，身份和访问管理）Identity Center（身份中心）能关联身份源，并向组分配目标账号及权限集。SCP 仅划定权限边界，不负责登录或授予权限。"},
{"id":"saa-v1-055","domain":1,"category":"scenario","topic":"安全 · 跨账号委托","prompt":"一家 SaaS 厂商需要从客户账号读取 CloudWatch 指标。厂商服务通过同一个 AWS 账号服务多个客户，客户不能交出长期凭证。如何防止另一个客户误引导厂商读取本客户？","choices":["在客户账号建立受限 IAM 角色，信任厂商指定角色并要求该客户特有的 ExternalId，由厂商调用 AssumeRole","客户创建 IAM 用户并将访问密钥交给厂商，要求月度轮换","角色信任所有 AWS 账号，限制读取动作即可","角色信任厂商账号，给角色名加一段客户名称即可"],"correct":[0],"explanation":"STS（Security Token Service，安全令牌服务）AssumeRole 可提供短期凭证。信任策略核对客户特有的 ExternalId 可防混淆代理；只修改角色名不等于校验客户上下文。"},
{"id":"saa-v1-056","domain":1,"category":"scenario","topic":"安全 · S3 对象归属","prompt":"多账号批处理需向中央桶上传对象。新对象应由桶账号持有、统一用桶策略管理，不按单个对象维护 ACL。已明确允许修改客户端，且不希望依赖客户端每次上传都设置对象 ACL。哪两项？","choices":["保留 Object Writer 并依赖上传者逐个授权","启用 S3 Object Ownership 的 Bucket owner enforced","在每个对象上设置 public-read ACL","通过桶策略和上传方的 IAM 权限只授权指定上传角色与前缀","只启用 S3 Versioning，保持目前 ACL 设置"],"correct":[1,3],"explanation":"ACL（Access Control List，访问控制列表）在 Bucket owner enforced 下会关闭，桶所有者拥有对象，再用策略管理跨账号写入。Object Writer 模式不能集中取得对象归属。"},
{"id":"saa-v1-057","domain":1,"category":"scenario","topic":"安全 · 应用层鉴权","prompt":"面向消费者的 Web 应用自带登录页面。其 API Gateway HTTP API 应验证用户令牌、检查报表接口所需 scope，并拒绝匿名请求。团队希望尽量使用托管能力。怎么做？","choices":["只开启 CORS，允许应用的域名","公开所有 API 路由，用 API key 判断用户身份","只配置 CloudFront OAC 来判定最终用户身份","使用支持 OpenID Connect 的身份提供方签发访问令牌，为 HTTP API 设置 JWT 授权器和 scope"],"correct":[3],"explanation":"JWT（JSON Web Token，JSON 网络令牌）授权器可验证令牌签发者、受众及所需 scope。CORS 控制浏览器跨源访问，不等于身份验证；API key 也不能可靠授权最终用户。"},
{"id":"saa-v1-058","domain":1,"category":"scenario","topic":"安全 · 审计数据事件","prompt":"CloudTrail 现有跟踪已保存账号的管理事件。需要追查谁读取了私有财务桶中的具体对象，且不想把所有桶的读取操作都纳入日志计费。选什么？","choices":["只打开 CloudTrail 管理事件中的 Read 复选框","为指定桶配置 CloudTrail S3 数据事件，按需要捕获对象只读事件","只给该桶开启版本控制","开启 VPC Flow Logs，读取其中的对象键"],"correct":[1],"explanation":"GetObject 属于 S3 数据事件，不是管理事件。可按资源和读写条件筛选；VPC（Virtual Private Cloud，虚拟私有云）Flow Logs 不是应用层对象审计。"},
{"id":"saa-v1-059","domain":1,"category":"scenario","topic":"安全 · 自动找敏感数据","prompt":"安全团队担心业务人员把身份证件或支付数据存入多个 S3 桶。希望定期发现高风险对象并生成安全发现，不改变对象内容。哪项托管服务最直接？","choices":["Amazon GuardDuty 只采集 VPC Flow Logs","AWS Config 只检查桶是否公有","Amazon Macie 执行针对这些 S3 桶的敏感数据发现任务","AWS WAF 看应用进入的上传请求"],"correct":[2],"explanation":"Macie 可分类 S3 中的敏感数据并生成发现。Config 的公开性检测能发现权限风险，但不能判定对象本身是否包含敏感信息。"},
{"id":"saa-v1-060","domain":1,"category":"scenario","topic":"安全 · 身份与上传隔离","prompt":"移动端用户登录后需直传私有 S3，只能访问本人目录；部分用户可重新安装应用，不能将长期访问密钥烧进安装包。哪项较合适？","choices":["使用 Cognito 身份池换取临时凭证，用 IAM 权限策略限制到各身份的对象前缀","为所有已登录用户签发同一 IAM 用户的访问密钥","只使用认知用户池的 ID token 直接作为 S3 访问密钥","仅配置 CORS，将上传限制到移动端域名"],"correct":[0],"explanation":"Cognito 用户池负责用户身份；身份池可把登录凭据交换为 AWS 临时凭证。S3 最小权限由 IAM 策略实施；用户池令牌不是 S3 的签名密钥。"},
{"id":"saa-v1-061","domain":2,"category":"scenario","topic":"韧性 · 可审核长流程","prompt":"理赔流程包含异步人工审批，最长要等七天；之后再调用计费服务，失败可退避重试。需要从执行历史定位每一步，且不想维护轮询 EC2。哪项适合？","choices":["Lambda 调用后持续阻塞等待人工回复","Step Functions Express 工作流，靠执行超时等待七天","Step Functions Standard 工作流，适用任务令牌回调并给下游配置重试","单条 SQS 消息的可见性超时设七天"],"correct":[2],"explanation":"Standard 工作流可运行长达一年并支持等待任务令牌回调，有执行历史。Express 运行时间最多五分钟，不支持该回调集成方式。"},
{"id":"saa-v1-062","domain":2,"category":"scenario","topic":"韧性 · Aurora 跨区切换","prompt":"Aurora PostgreSQL 的东京主集群要支持大阪本地读，并在东京区域失效时恢复写入；允许短时复制滞后，不接受仅在每天备份后才能恢复。哪两项？","choices":["只在东京增加一个 Aurora Reader","建立 Aurora Global Database 的大阪辅助集群","灾害时只改变 DNS，不改变数据库写入角色","定期复制逻辑备份作为唯一异地副本","制定并测试辅助集群晋升、写入端点及应用切换流程"],"correct":[1,4],"explanation":"Aurora 全球数据库提供跨区域异步复制和辅助区读取。非计划故障时需切换写入能力并验证恢复点；同一区域的 Reader 不能覆盖整区故障。"},
{"id":"saa-v1-063","domain":2,"category":"scenario","topic":"韧性 · 逻辑误写恢复","prompt":"数据库在 14:17 被一次有误的应用发布批量改错字段。主库和只读副本都仍正常。希望先在隔离实例找回发布前数据，不能覆盖现有主库。应怎么做？","choices":["在启用自动备份的前提下对 RDS 做指定时间点恢复，创建恢复到 14:16 的新实例","将只读副本直接提升为主库，并假定它没有复制误写","启用 Multi-AZ 并立即触发故障切换","把当前主库导出到 S3，再用新实例导入"],"correct":[0],"explanation":"PITR（Point-in-Time Recovery，时间点恢复）利用备份和事务日志创建新实例。只读副本和高可用备用实例通常也会复制逻辑误写，不能当作历史版本。"},
{"id":"saa-v1-064","domain":2,"category":"scenario","topic":"韧性 · 错误批次隔离","prompt":"Lambda 从标准 SQS 队列每批取 10 条记录。有时只有一条失败，要让成功处理的记录不因该失败而一起重试，并隔离持续失败的记录。哪两项？","choices":["把 SQS visibility timeout 调成 0","启用 Lambda 事件源映射的 partial batch response，只返回失败项","强制所有批次只取一次，错误直接丢掉","给源队列配置重投策略和 DLQ","增加 Lambda 内存以替代错误处理"],"correct":[1,3],"explanation":"Partial batch response 让 Lambda 只报告失败的记录；DLQ（Dead-Letter Queue，死信队列）隔离多次失败项。可见性超时设为零会令在处理的记录立即重新可见。"},
{"id":"saa-v1-065","domain":2,"category":"scenario","topic":"韧性 · 弹性桥接","prompt":"付款服务收到一个来自外部合作方的状态事件，需按事件字段路由到不同团队账号，并考虑个别目标临时不可用。运维希望独立配置目标重试，不在生产者代码里写各团队端点。选什么？","choices":["用一个 SQS 标准队列供所有团队竞争消费","每个团队逐一给付款服务一个可写数据库密码","在 Route 53 为各团队记录设置权重","用 Amazon EventBridge 事件总线与规则选择目标，对目标配置重试和死信队列"],"correct":[3],"explanation":"EventBridge 能按字段匹配和路由，目标失败可基于规则重试并送入 DLQ。共享一个 SQS 队列不能把同一事件可靠地分别交给每个消费者。"},
{"id":"saa-v1-066","domain":2,"category":"scenario","topic":"韧性 · 备份隔离","prompt":"安全团队需要防止生产账号权限泄露导致所有备份一并被删。团队已经运营组织级 AWS Backup，要求单独由备份账号管理，保留期内不可人为删除已锁定的恢复点。哪个组合最符合？","choices":["跨账号复制备份到受支持的独立账号备份保管库，在目标端使用 Backup Vault Lock 合规模式","在同生产账号增加快照但不改变保管策略","只建异地只读副本，副本在线用于报表","使用 S3 Versioning 替代各服务的备份策略"],"correct":[0],"explanation":"跨账号复制减少源账号失陷波及备份的风险；Vault Lock 合规模式锁定后限制恢复点的删除和保留期变化。同账号多份快照仍暴露给该账号的权限。"},
{"id":"saa-v1-067","domain":2,"category":"scenario","topic":"韧性 · 专线冗余","prompt":"总部和 AWS 已有专线。新要求维护任一物理线路或任一 Direct Connect 接入地点故障时，高优先级流量仍可经专线通信。容量已按单链路承受压力设计。优先怎么做？","choices":["在同一物理链路上创建多个 VIF","在同一接入机房买两条线并仅连接同一家设备","在不同 Direct Connect 接入地点部署独立连接，并配置冗余路由","只加公网 VPN 辅助原有专线，将备用流量仍定义为专线"],"correct":[2],"explanation":"VIF（Virtual Interface，虚拟接口）是逻辑接口，不能改变物理或站点故障范围。独立地点的连接才覆盖题设的接入地点级失败。"},
{"id":"saa-v1-068","domain":2,"category":"scenario","topic":"韧性 · 恶意修改隔离","prompt":"源桶已经开启版本控制，研发团队不断覆盖数据。另一地区需要持续保留经批准的对象副本；源桶普通删除产生的删除标记不能让异地默认读也立即消失。哪项正确？","choices":["配置 S3 跨区域复制到已开启版本控制的桶，并保持删除标记复制关闭","每天把全桶镜像到异地并强制删除目标多余对象","关闭源桶版本控制，再启用跨区域复制","只启用 S3 同一区域复制，再手工改变桶的 Region"],"correct":[0],"explanation":"CRR（Cross-Region Replication，跨区域复制）要求源和目标桶启用版本控制；禁用删除标记复制可让简单源删除不传播该标记。跨区复制是异步的，已有对象是否需回填应单独判断。"},
{"id":"saa-v1-069","domain":3,"category":"scenario","topic":"性能 · Kinesis 独立读取","prompt":"多个团队并行从同一 Kinesis 数据流实时读数据。新加分析消费者后，其他消费者常争抢每分片的共享读取吞吐；要求不为每队复制一条数据流。选什么？","choices":["把各队列的 GetRecords 调用频率都调高","调整分区键但不改变共享读取方式","使用 Kinesis Enhanced Fan-Out，为各已注册消费者提供独立读取能力","把所有消费者改成统一一个实例轮流取数据"],"correct":[2],"explanation":"Kinesis Enhanced Fan-Out（增强扇出）让已注册消费者拥有每个分片的专用读取吞吐，不与共享 GetRecords 带宽竞争。分片只改键不保证消除读争抢。"},
{"id":"saa-v1-070","domain":3,"category":"scenario","topic":"性能 · Lambda 首次请求","prompt":"同步接口的 Lambda 调用量平稳，但 Java 初始化在扩容时明显增加延迟。要求已预知的流量时段尽可能减少冷启动，函数发布可用版本和别名。哪项最直接？","choices":["给该别名设置预置并发，按已知时段提前扩容","只提高函数的保留并发量","把 API Gateway 集成超时调长","让 Lambda 日志保留期变短"],"correct":[0],"explanation":"Provisioned Concurrency（预置并发）预先初始化执行环境，适合已知峰值。Reserved Concurrency（保留并发）保障或限制并发配额，不会预热实例。"},
{"id":"saa-v1-071","domain":3,"category":"scenario","topic":"性能 · 连接风暴","prompt":"短时间内大量 Lambda 并发访问支持的 RDS PostgreSQL 实例。慢查询并不明显，数据库 CPU 尚有余裕，但应用不断建连导致连接被拒。要优先处理连接复用，且保留关系数据库。选什么？","choices":["直接加只读副本，但所有函数仍连接原来的端点","让每次请求新建更多并行连接","用 ElastiCache 完全替代现有关系数据库","部署 RDS Proxy，并让函数连接代理端点"],"correct":[3],"explanation":"RDS Proxy 维护可复用的数据库连接池，有助于吸收并发连接波动。因所有连接还指向原数据库，新增只读副本并不会自动减少原数据库连接。"},
{"id":"saa-v1-072","domain":3,"category":"scenario","topic":"性能 · Athena 扫描控制","prompt":"团队用 Athena 对 2 TB/日的 S3 日志执行最近一到两天的分析，每次只读少量列。现有日志是单一路径的 JSON。要同时减少查询物理扫描量和常用查询等待，选哪两项？","choices":["将文件转换为 Parquet 等列式压缩格式","把所有日志合并为一个不分区的大 JSON 文件","按查询常用的日期列对数据和表分区，并在查询中使用该列过滤","每次执行 SELECT * 后在应用内选列","将 S3 文档转入需要恢复的归档层供 Athena 直接查询"],"correct":[0,2],"explanation":"列式文件允许 Athena 只读需要的列，按日期分区并过滤可以跳过无关对象。单纯的 WHERE 条件若没有合适布局，不一定避免扫描其余文件。"},
{"id":"saa-v1-073","domain":3,"category":"scenario","topic":"性能 · Windows 共享文件","prompt":"多个可用区中的 Windows 服务依赖 SMB、现有 Active Directory 账号与 NTFS 权限。新环境希望用托管共享文件系统并容忍单可用区故障。不改应用的文件协议，选什么？","choices":["Amazon EFS Regional，直接使用 SMB 和 NTFS 权限","Amazon FSx for Windows File Server 采用 Multi-AZ 部署，加入适当的目录服务","Amazon S3 私有桶，由旧程序使用原 SMB 路径","单台 Windows EC2 用本地磁盘，其他实例改用 SFTP"],"correct":[1],"explanation":"SMB（Server Message Block，文件共享协议）与 NTFS（New Technology File System）的现有权限要求适合 FSx for Windows File Server。EFS 是 NFS 文件服务，不能直接提供相同的协议与权限语义。"},
{"id":"saa-v1-074","domain":3,"category":"scenario","topic":"性能 · S3 并行读取","prompt":"分析作业要持续读取单个 S3 大对象中多个互不重叠的已知偏移区间，每次只解析其中少数块。文件格式支持从任意块开始解码。怎样降低单次读取的数据量并提高并行吞吐？","choices":["先用单个 GetObject 请求下载完整对象，再由处理器切成多个区块","通过重复 CopyObject 将整个对象完整复制到每个计算节点","用多条带 Range 的 GetObject 请求并发获取所需字节范围","每个字节段分别更换 S3 存储类别"],"correct":[2],"explanation":"S3 GetObject 支持字节范围读取；并发请求可独立取用各块。完整下载后才拆分仍会传输所有字节，不满足减少每次读取量。"},
{"id":"saa-v1-075","domain":3,"category":"scenario","topic":"性能 · Redis 分片","prompt":"在线 Redis OSS 缓存绝大多数请求都命中，但分布在不同键的写入量超出单个主节点能力。应用客户端支持集群发现，不要求跨槽原子写入。如何扩展写吞吐？","choices":["维持禁用集群模式，只给分片追加只读副本","使用 ElastiCache 支持的集群模式分片，将多个键分散到不同主节点","按小时把缓存迁到 S3，以取得对象级扩展","只增加节点的副本数，并让副本接收所有写入"],"correct":[1],"explanation":"集群模式让不同哈希槽由不同分片的主节点承担，可横向扩展分布均匀的写入。只读副本不分担主节点写吞吐。"},
{"id":"saa-v1-076","domain":3,"category":"scenario","topic":"性能 · 分析并行化","prompt":"一个 Lambda 顺序处理数万 S3 对象并经常超时。对象之间互不依赖，但下游数据库有严格的同时写入上限，失败条目要单独处理。希望用托管工作流管理并行；选哪两项？","choices":["把 Lambda timeout 设为 2 小时","用 Step Functions Distributed Map 为对象并行调度子执行","把并发无限制提高以尽快完成","根据下游容量为 Map 设置最大并发并单独处理失败项","换成一个跨对象的全局锁，仍顺序处理"],"correct":[1,3],"explanation":"Distributed Map（分布式映射）把大清单分发给并行子工作流；MaximumConcurrency 可防止压垮数据库。Lambda 单次最长十五分钟，单纯放大超时不能解决。"},
{"id":"saa-v1-077","domain":4,"category":"scenario","topic":"成本 · 无状态 NVMe","prompt":"渲染工作节点每次开机从 S3 下载数据，永久结果写回 S3。高吞吐草稿和缓存可随实例丢失，当前按节点购买的大容量 EBS 主要存这些临时文件。现有实例系列有相应本地盘选项。怎么降低这部分成本？","choices":["将临时数据切到合适实例系列的本地 Instance Store，最终结果仍落 S3","把临时工作目录都改到 S3 Glacier Deep Archive","提高 EBS 容量以为所有缓存留更大空间","改用需要长期保存的每节点 EFS 文件系统"],"correct":[0],"explanation":"Instance Store（实例存储）是主机直连临时盘，实例停止或硬件故障可能丢数据。题中临时数据可重建，永久输出有 S3；需按实际实例和卷价核算节省。"},
{"id":"saa-v1-078","domain":4,"category":"scenario","topic":"成本 · 自动关闭闲置","prompt":"多个团队运行各自的开发 EC2，工作日 09:00–18:00 才使用。大多数实例有持久 EBS 根卷；暂时不能容器化。希望保留实例与数据且自动降低停工时段费用。选哪项？","choices":["购买 Dedicated Hosts 并长期保持开机","删除每个实例并手工恢复快照到新实例","按环境标签识别开发实例，用自动化在非使用时段停止、工作前启动，保留 EBS","设置 CloudWatch CPU 告警，但不改变实例运行状态"],"correct":[2],"explanation":"停止受支持的 EBS-backed EC2 后，不产生实例计算使用费，但 EBS 等仍计费。只设置告警不停止资源。上线前需区分开发环境与不能停的实例。"},
{"id":"saa-v1-079","domain":4,"category":"scenario","topic":"成本 · 短期热与归档分流","prompt":"公司有两个不同数据集：临时中间文件每天产生且仅保留 10 天，期间访问频繁；另外的审计文件需要保留多年且访问极少、可等待检索。希望避免最短存储期的额外费用，选哪两项？","choices":["临时文件写入 S3 Standard，并用生命周期规则 10 天后过期","临时文件全部放到最短计费 30 天的 S3 Standard-IA，仍在第 10 天删","临时文件放入 Deep Archive，到第 10 天删并为所有读请求先发起恢复","按数据前缀或标签区分规则，将多年审计文件转入合适的 Glacier 类别","所有数据使用统一的 10 天过期规则"],"correct":[0,3],"explanation":"短期热数据适用不设最短存储期限的 Standard；低频长期数据可分开用归档。Standard-IA、Glacier 类别的最短存储期限会使提前删除不一定省钱。"},
{"id":"saa-v1-080","domain":4,"category":"scenario","topic":"成本 · 公网 IPv4","prompt":"一个只给内网用的批处理集群有大量公网 IPv4，但实际需要的两个依赖是同区 S3 与 DynamoDB。所有作业由同一区 VPC 内部触发。团队想移除公网地址与不必要的公网流量、不增接口端点小时费。选哪两项？","choices":["保留节点公网 IPv4，以便访问私有服务","使用私有子网，启动时不向实例分配公网 IPv4","为私有服务器部署面向互联网的 ALB","为两个服务分别使用 VPC Gateway Endpoint 并关联工作节点的路由表","使用 per-AZ interface endpoint 替代所有网关端点"],"correct":[1,3],"explanation":"S3 和 DynamoDB 都有同区 Gateway Endpoint（网关端点），不收端点小时费。配好路由和授权后不需要给工作节点分配公网 IPv4；接口端点可能产生额外小时和流量费用。"},
{"id":"saa-v1-081","domain":4,"category":"scenario","topic":"成本 · 备份保留","prompt":"应用已有跨可用区持续运行的生产环境。业务要求保留最近 14 天的细粒度 EBS 备份和每月一份长期备份。现有每小时的所有备份无限保留，费用持续增长。哪项可自动治理且保留规定恢复点？","choices":["把历史快照都保留，只停止给新卷设置备份","关掉快照，仅依赖 Multi-AZ","增加所有快照创建频率但只保留 7 天","在 AWS Backup 按所需频率和保留期设置不同备份规则，分别管理小时和月度恢复点，并核查旧快照依赖"],"correct":[3],"explanation":"备份计划可给规则配置不同频率、生命周期与保留期。单独维护小时和月度恢复点避免无限保留全部备份；多可用区运行不能替代可回到过去的备份。"},
{"id":"saa-v1-082","domain":4,"category":"scenario","topic":"成本 · 非常驻关系引擎","prompt":"一个支持暂停的 Aurora Serverless v2 版本用于测试，数据库常在夜里连续数小时无连接，团队允许第一条查询有恢复等待时间。需要保留关系模型并希望减少闲置计算费。选什么？","choices":["把最大 ACU 调到最高，以减少每次测试的持续时间","把最小容量设置为 0 ACU 并配置空闲自动暂停值，确认没有连接阻止暂停","开一个始终运行的只读实例，用它担当暂停检测","删除数据库并依赖每次从审计日志恢复"],"correct":[1],"explanation":"ACU（Aurora Capacity Unit，Aurora 容量单位）最低为 0 且版本支持时可在符合条件的空闲期自动暂停计算；存储等费用仍可能发生。持续连接或不兼容配置可阻止暂停。"},
{"id":"saa-v1-083","domain":4,"category":"scenario","topic":"成本 · 日志级别与保留","prompt":"四十个服务把所有 debug 日志长期写入 CloudWatch Logs。合规只要求留存最近 30 天的应用日志，安全审计日志有另一独立保留策略；平台需继续保留应用错误查询。怎么降低应用日志的摄入与存储费用？","choices":["只改仪表盘采样，仍摄入与保存所有日志","将所有应用日志流量复制到另一个永不删除的日志组","生产默认收敛到合理级别，并给应用日志组设置 30 天保留；不动独立审计组","只把日志组保留设 30 天，但继续不必要地摄入海量 debug"],"correct":[2],"explanation":"按源头限制非必要的 debug 量能减少摄入；保留期限降低长期存储。只缩短保留期只影响存储量，不会降低仍在发生的摄入量。"}
]
$saa_extra_json$::jsonb);
create temporary table saa_extra_questions on commit drop as
select q.*
from saa_extra_seed s cross join lateral jsonb_to_recordset(s.items)
  as q(id text, domain smallint, category text, topic text, prompt text, explanation text, choices jsonb, correct jsonb);
create temporary table saa_extra_options on commit drop as
select q.id as question_id, (a.n - 1)::smallint as position, a.label,
  q.correct @> jsonb_build_array(a.n - 1) as is_correct
from saa_extra_questions q cross join lateral jsonb_array_elements_text(q.choices) with ordinality as a(label,n);

-- Serialize against concurrent catalog changes. Do not lock or scan users' answer history.
lock table public.saa_catalog_questions, public.saa_catalog_options in share row exclusive mode;
do $saa_extra$
declare
  present integer;
begin
  if (select count(*) from saa_extra_questions) <> 32
    or (select count(distinct id) from saa_extra_questions) <> 32
    or exists(select 1 from saa_extra_questions
      where id !~ '^saa-v1-(05[2-9]|06[0-9]|07[0-9]|08[0-3])$'
        or category <> 'scenario'
        or domain not between 1 and 4
        or jsonb_array_length(correct) not in (1,2)
        or jsonb_array_length(choices) <> jsonb_array_length(correct) + 3)
    or exists(select 1 from saa_extra_options o join saa_extra_questions q on q.id = o.question_id
      group by o.question_id,q.correct
      having count(distinct o.label) <> count(*) or count(*) filter (where o.is_correct) <> jsonb_array_length(q.correct))
  then raise exception 'Invalid additional question seed'; end if;
  if not exists(select 1 from public.saa_catalog_questions where id = 'saa-v1-051' and category = 'scenario')
    then raise exception 'Install the existing question catalog first'; end if;

  select count(*) into present from public.saa_catalog_questions q join saa_extra_questions x on x.id = q.id;
  if present not in (0,32) then
    raise exception 'Partial added catalog (% of 32 IDs); aborting without updates',present;
  end if;
  if present = 0 then
    insert into public.saa_catalog_questions (id,domain,category,topic,prompt,explanation,is_published)
      select id,domain,category,topic,prompt,explanation,true from saa_extra_questions;
    insert into public.saa_catalog_options(question_id,position,label,is_correct)
      select question_id,position,label,is_correct from saa_extra_options;
  else
    if exists(
      select 1 from public.saa_catalog_questions q join saa_extra_questions x on x.id = q.id
      where (q.domain,q.category,q.topic,q.prompt,q.explanation,q.is_published)
        is distinct from (x.domain,x.category,x.topic,x.prompt,x.explanation,true))
      or exists(
        (select o.question_id,o.position,o.label,o.is_correct from public.saa_catalog_options o
          join saa_extra_questions x on x.id = o.question_id
          except select question_id,position,label,is_correct from saa_extra_options)
        union all
        (select question_id,position,label,is_correct from saa_extra_options
          except select o.question_id,o.position,o.label,o.is_correct from public.saa_catalog_options o
            join saa_extra_questions x on x.id = o.question_id))
    then raise exception 'Existing IDs differ from the proposed additions; no changes were made'; end if;
  end if;
end
$saa_extra$;
commit;
select q.category, count(distinct q.id) as questions, count(o.position) as choices
from public.saa_catalog_questions q join public.saa_catalog_options o on o.question_id=q.id
where q.is_published group by q.category order by q.category;
