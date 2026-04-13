# Trouble Shoot 排查平台深度解读

## 一、项目概述

### 1.1 项目定位
Trouble Shoot 是一个**问题排查平台**，主要用于追踪和分析设计协作工具（类似 Figma/MasterGo）中的用户操作日志、文件变更、会话信息等。它通过聚合多个数据源（Changeset、Message、C++ Log、Layer 数据等），帮助开发人员和测试人员快速定位问题。

### 1.2 核心功能模块

```
┌─────────────────────────────────────────────────────────────┐
│                    Trouble Shoot 排查平台                     │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────────────┐    ┌──────────────────┐              │
│  │   Changeset 查询  │    │   Session 查询    │              │
│  │   (变更集追踪)    │    │   (会话信息追踪)  │              │
│  └──────────────────┘    └──────────────────┘              │
│           │                      │                          │
│           ▼                      ▼                          │
│  ┌──────────────────┐    ┌──────────────────┐              │
│  │   Message 获取    │    │   性能数据采集    │              │
│  │   (消息内容解析)  │    │   (错误日志/崩溃) │              │
│  └──────────────────┘    └──────────────────┘              │
│           │                                                 │
│           ▼                                                 │
│  ┌──────────────────┐                                       │
│  │   Layer 数据提取  │                                       │
│  │   (图层信息解析)  │                                       │
│  └──────────────────┘                                       │
│           │                                                 │
│           ▼                                                 │
│  ┌──────────────────┐                                       │
│  │   C++ Log 关联    │                                       │
│  │   (底层日志追踪)  │                                       │
│  └──────────────────┘                                       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 二、系统架构

### 2.1 技术栈

| 组件 | 技术选型 | 说明 |
|------|---------|------|
| Web 框架 | Django | 主后端框架 |
| 异步任务 | Celery + Redis | 分布式任务队列 |
| 数据库 | MySQL | 数据存储 |
| 日志检索 | Elasticsearch | 日志查询 |
| 定时任务 | django-celery-beat | 任务调度 |
| 部署方式 | uWSGI + Nginx | 生产环境部署 |

### 2.2 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                         客户端层                                 │
│                    (前端/Postman/API 调用)                        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Nginx (反向代理)                            │
│                    端口：8006( prod ) / 8009( dev )              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    uWSGI 应用服务器                               │
│                    端口：8001( prod ) / 8002( dev )              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Django 应用层                               │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐    │
│  │ trouble_shoot│  │ utilities   │  │ scheduler_tools     │    │
│  │ (排查平台)   │  │ (通用工具)  │  │ (调度工具)          │    │
│  └─────────────┘  └─────────────┘  └─────────────────────┘    │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐    │
│  │ short_link  │  │ eval_import │  │ case_manage         │    │
│  │ (短链接)    │  │ (评测导入)  │  │ (案例管理)          │    │
│  └─────────────┘  └─────────────┘  └─────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              │               │               │
              ▼               ▼               ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│    MySQL 数据库   │ │   Redis(Celery)  │ │ Elasticsearch    │
│  - Task          │ │   - 任务队列      │ │   - C++ Log      │
│  - Changeset     │ │   - 结果缓存      │ │   - Session 日志  │
│  - Message       │ │                  │ │   - ChangesetMgr │
│  - LayerData     │ │                  │ │     Log          │
│  - SessionData   │ │                  │ │                  │
└──────────────────┘ └──────────────────┘ └──────────────────┘
```

---

## 三、核心业务流程详解

### 3.1 Changeset 查询流程（主流程）

这是 Trouble Shoot 最核心的功能，用于追踪用户对文件的修改历史。

```mermaid
flowchart TD
    A[客户端发起查询请求] --> B{POST /create_search_task}
    B --> C[参数校验]
    C --> D{参数是否合法？}
    D -->|否 | E[返回错误信息]
    D -->|是 | F[创建 Task 记录]
    
    F --> G[documentId → fileKey 转换]
    G --> H{转换成功？}
    H -->|否 | I[返回错误：无关联 fileKey]
    H -->|是 | J[启动 Celery 异步任务链]
    
    J --> K[fetch_changeset<br/>获取变更集列表]
    K --> L{获取成功？}
    L -->|失败 | M[标记 task_status=failed]
    L -->|成功 | N[存储 OriginalChangeset]
    
    N --> O[并行执行子任务]
    O --> P1[fetch_message<br/>获取消息内容]
    O --> P2[fetch_layer_data<br/>获取图层数据]
    
    P1 --> Q1{获取成功？}
    Q1 -->|是 | R1[存储 OriginalMessage<br/>关联 Changeset]
    Q1 -->|否 | S1[标记 message_status=failed]
    
    P2 --> Q2{需要查询 layerId?}
    Q2 -->|否 | R2[标记 fetch_layer_status=跳过]
    Q2 -->|是 | T2[下载 mg 文件 turtle 格式]
    
    T2 --> U2[turtle → JSON 转换]
    U2 --> V2[解析 JSON 提取 layer 信息]
    V2 --> W2[存储 LayerData]
    W2 --> X2[标记 fetch_layer_status=success]
    
    R1 --> Y[更新 task 状态]
    X2 --> Y
    R2 --> Y
    
    Y --> Z[任务完成<br/>可查询结果]
    
    style A fill:#e1f5ff
    style Z fill:#d4edda
    style E fill:#f8d7da
    style I fill:#f8d7da
    style M fill:#f8d7da
    style S1 fill:#fff3cd
```

#### 3.1.1 详细步骤说明

**步骤 1：创建任务** (`views.create_search_task`)

```python
# 接收参数
{
    "env": "0",           # 环境：0=prod, 1=dev, 2=pre
    "startTime": "xxx",   # 开始时间（必填）
    "endTime": "xxx",     # 结束时间（必填）
    "userId": "xxx",      # 用户 ID（可选）
    "layerId": "xxx",     # 图层 ID（可选，用于高级筛选）
    "file_ident": "xxx"   # documentId 或 fileKey（必填）
}
```

**步骤 2：documentId → fileKey 转换**

如果用户提供的是 documentId，需要通过 `DocumentIdToFileKey` 工具转换为 fileKey：
- 调用内部 API 查询关联关系
- 失败则返回错误码，提示用户使用 fileKey

**步骤 3：异步任务链执行** (`tasks.go_fetch_log_task`)

采用 Celery 的 chain + group 模式：
```python
chain(
    fetch_changeset.s(params, task_id),  # 第一步：获取 changeset
    group(                                # 并行执行
        fetch_message.s(),               # 获取 message
        fetch_layer_data.s()             # 获取 layer 数据
    )
).apply_async()
```

---

### 3.2 fetch_changeset 任务详解

```mermaid
flowchart TD
    A[fetch_changeset 任务开始] --> B[查询 Task 记录]
    B --> C{Task 存在？}
    C -->|否 | D[返回错误：Task 不存在]
    
    C -->|是 | E[初始化 ChangeSet 工具]
    E --> F[首次 API 请求<br/>获取总条数]
    F --> G{响应状态？}
    
    G -->|no such fileKey| H[task_status=3<br/>返回错误]
    G -->|changeset 为空 | I[task_status=4<br/>返回空数据]
    G -->|其他错误 | J[task_status=2<br/>返回失败]
    G -->|成功 | K[获取 total 和 list]
    
    K --> L{total > pageSize?}
    L -->|是 | M[分页轮询]
    M --> N[循环请求所有页]
    N --> O[合并所有 changeset]
    
    L -->|否 | O
    
    O --> P[bulk_create 存入数据库]
    P --> Q[更新 task_status=success]
    Q --> R[返回成功状态]
    
    style H fill:#f8d7da
    style I fill:#fff3cd
    style J fill:#f8d7da
    style R fill:#d4edda
```

#### 关键代码逻辑

```python
# common/changeset_tools.py
def get_all_changeset(self, params):
    # 1. 首次请求获取总数
    fetch_status = self.get_changeset(params)
    total = fetch_status["data"]["data"]["total"]
    
    # 2. 如果需要分页，计算页数并轮询
    if total > len(changeset_list):
        pNum = math.ceil(total / params["pageSize"])
        for i in range(1, pNum + 1):
            params["pageNumber"] = i
            res = self.get_changeset(params)
            change_set_list.extend(res["data"]["data"]["list"])
    
    # 3. 批量写入数据库
    OriginalChangeset.objects.bulk_create(change_sets)
```

---

### 3.3 fetch_message 任务详解

```mermaid
flowchart TD
    A[fetch_message 任务开始] --> B[查询 Task 和 Changesets]
    B --> C[遍历每个 Changeset]
    
    C --> D[提取 fileKey 和 idx]
    D --> E[调用 Message API]
    E --> F{API 响应？}
    
    F -->|status=0| G[解析 message 内容]
    G --> H[处理转义字符]
    H --> I[尝试 JSON 解析]
    I --> J[创建 OriginalMessage]
    J --> K[关联到 Changeset]
    
    F -->|status≠0| L{重试次数 < 2?}
    L -->|是 | E
    L -->|否 | M[创建失败记录]
    M --> K
    
    K --> N{还有 Changeset?}
    N -->|是 | C
    N -->|否 | O[更新 message_status=success]
    
    O --> P[任务完成]
    
    style P fill:#d4edda
    style M fill:#fff3cd
```

#### 消息处理特点

1. **重试机制**：每个 message 最多重试 2 次
2. **转义处理**：处理 `\\\\\"` 等特殊字符
3. **容错解析**：JSON 解析失败时保留原始字符串
4. **关联存储**：Message 与 Changeset 通过外键关联

---

### 3.4 fetch_layer_data 任务详解

这是最复杂的子任务，涉及文件下载、格式转换和数据解析。

```mermaid
flowchart TD
    A[fetch_layer_data 开始] --> B{是否需要查询 layerId?}
    B -->|否 | C[标记 status=9 跳过]
    C --> D[任务结束]
    
    B -->|是 | E[初始化 MGFileTools]
    E --> F[阶段 0: downloading file]
    F --> G[下载 turtle 文件]
    G --> H{下载成功？}
    H -->|否 | I[status=1 下载失败]
    I --> D
    
    H -->|是 | J[阶段 2: turtle to json]
    J --> K[调用 turtle 命令行工具转换]
    K --> L{转换成功？}
    L -->|否 | M[status=3 转换失败]
    M --> D
    
    L -->|是 | N[阶段 4: load json]
    N --> O[读取并清理 JSON 文件]
    O --> P[JSON 解析]
    P --> Q{解析成功？}
    Q -->|否 | R[status=5 解析失败]
    R --> D
    
    Q -->|是 | S[阶段 6: fetch layer data]
    S --> T[按 layerId 过滤图层]
    T --> U{找到 layer?}
    U -->|否 | V[记录空结果]
    U -->|是 | W[提取 layer 信息]
    
    W --> X{是否是组件实例？}
    X -->|是 | Y[获取 inheritFrom 组件]
    Y --> Z[提取组件 styles 和 paints]
    Z --> AA[提取 layer styles 和 paints]
    
    X -->|否 | AA
    
    AA --> AB[创建 LayerData 记录]
    AB --> AC[status=8 成功]
    AC --> D
    
    style D fill:#e1f5ff
    style I fill:#f8d7da
    style M fill:#f8d7da
    style R fill:#f8d7da
    style AC fill:#d4edda
```

#### 图层数据结构

```python
# 最终存储的 layerData 结构
{
    "layer": {...},              # 图层基本信息
    "layer_styles": [...],       # 图层样式
    "layer_paints": [...],       # 图层填充
    "component": {...},          # 组件信息（如果是实例）
    "component_styles": [...],   # 组件样式
    "component_paints": [...]    # 组件填充
}
```

---

### 3.5 Session 查询流程

用于追踪用户会话信息，包括性能数据、错误日志等。

```mermaid
flowchart TD
    A[客户端发起 Session 查询] --> B{POST /create_session_task}
    B --> C[参数校验]
    C --> D[创建 SessionTask]
    
    D --> E[启动 Celery 任务 get_session]
    E --> F[查询 Elasticsearch]
    F --> G{查询成功？}
    
    G -->|否 | H[task_status=2 失败]
    G -->|是 | I{数据为空？}
    
    I -->|是 | J[task_status=3 空数据]
    I -->|否 | K[bulk_create 存储 SessionData]
    
    K --> L[task_status=1 完成]
    
    H --> M[返回结果]
    J --> M
    L --> M
    
    style A fill:#e1f5ff
    style M fill:#d4edda
    style H fill:#f8d7da
    style J fill:#fff3cd
```

#### Session 数据类型

| 模型 | 存储内容 |
|------|---------|
| SessionData | 会话基本信息 |
| SessionPerformanceData | 性能指标 |
| SessionFontData | 字体加载信息 |
| SessionResource | 资源加载情况 |
| SessionOfflineCache | 离线缓存数据 |
| SessionCrashData | 崩溃信息 |
| SessionErrorLog | 错误日志 |

---

## 四、数据模型设计

### 4.1 核心 ER 图

```mermaid
erDiagram
    Task ||--o{ OriginalChangeset : contains
    Task ||--o{ OriginalMessage : contains
    Task ||--o{ OriginalClog : contains
    Task ||--o{ OriginalChangesetManagerLog : contains
    Task ||--o{ LayerData : contains
    Task ||--o{ JoinedDataResult : contains
    
    OriginalChangeset }o--o| OriginalMessage : references
    OriginalChangeset }o--o| OriginalChangesetManagerLog : references
    OriginalChangesetManagerLog }o--o| OriginalClog : references
    
    SessionTask ||--o{ SessionData : contains
    SessionTask ||--o{ SessionPerformanceData : contains
    SessionTask ||--o{ SessionFontData : contains
    SessionTask ||--o{ SessionResource : contains
    SessionTask ||--o{ SessionOfflineCache : contains
    SessionTask ||--o{ SessionCrashData : contains
    SessionTask ||--o{ SessionErrorLog : contains
```

### 4.2 Task 状态机

```mermaid
stateDiagram-v2
    [*] --> doing: 创建任务
    
    state "TASK_STATUS" as ts {
        doing --> success: 获取 changeset 成功
        doing --> failed: 获取失败
        doing --> no_document: 无此 documentId/fileKey
        doing --> no_data: 数据为空
    }
    
    state "MESSAGE_STATUS" as ms {
        doing_ms: doing... --> success_ms: success
        doing_ms --> failed_ms: failed
    }
    
    state "FETCH_LAYER_STATUS" as fls {
        downloading: downloading file --> download_failed
        downloading --> turtle_to_json
        turtle_to_json --> transform_failed
        turtle_to_json --> load_json
        load_json --> load_failed
        load_json --> fetch_layer
        fetch_layer --> fetch_failed
        fetch_layer --> layer_success
        fetch_layer --> no_layer_op: 没有 layerId
        
        download_failed: download failed
        transform_failed: turtle to json failed
        load_failed: load json failed
        fetch_failed: fetch layer failed
        layer_success: success
        no_layer_op: 没有查找 layer 的操作
    }
```

---

## 五、API 接口清单

### 5.1 Changeset 相关接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/create_search_task/` | POST | 创建查询任务 |
| `/get_tasks` | GET | 获取所有任务列表 |
| `/view_result` | GET | 查看任务结果（支持分页和高级筛选） |
| `/fetch_c_log` | GET | 获取 C++ Log（通过 changeset_id） |
| `/get_full_data` | GET | 获取完整数据（message/change_set） |

### 5.2 Session 相关接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/create_session_task/` | POST | 创建 Session 查询任务 |
| `/get_session_tasks` | GET | 获取所有 Session 任务列表 |
| `/view_session_info` | GET | 查看 Session 详情 |

### 5.3 请求示例

#### 创建 Changeset 查询任务

```bash
curl -X POST http://localhost:8000/trouble_shoot/create_search_task/ \
  -H "Content-Type: application/json" \
  -d '{
    "env": "0",
    "startTime": "2024-01-01 00:00:00",
    "endTime": "2024-01-31 23:59:59",
    "userId": "user123",
    "layerId": "layer456",
    "file_ident": "doc_abc123"
  }'
```

#### 查看任务结果

```bash
curl -X GET "http://localhost:8000/trouble_shoot/view_result?task_id=1&field="
```

#### 高级筛选（按字段）

```bash
curl -X GET "http://localhost:8000/trouble_shoot/view_result?task_id=1&field=data.layers.id"
```

---

## 六、常见问题排查指南

### 6.1 任务状态异常

| 状态码 | 含义 | 排查方向 |
|--------|------|----------|
| task_status=2 | failed | 检查 changeset API 连通性 |
| task_status=3 | no such documentId/fileKey | 确认 documentId 是否正确 |
| task_status=4 | no data | 时间范围可能无数据 |
| message_status=2 | message 获取失败 | 检查 message API 和重试日志 |
| fetch_layer_status=1 | 下载失败 | 检查文件服务 URL 和网络 |
| fetch_layer_status=3 | turtle 转换失败 | 检查 turtle 工具路径和权限 |
| fetch_layer_status=5 | JSON 解析失败 | 检查文件格式是否损坏 |

### 6.2 日志位置

```bash
# Celery 任务日志
/workspace/trouble_shoot/celerylogs/
  ├── fetch_changeset/
  ├── fetch_message/
  ├── fetch_layer_data/
  └── get_session/

# Django 应用日志
/workspace/logs/
  ├── mglog/
  └── system/

# Celery Worker/Broker 日志
/workspace/logs/
  ├── celery_worker.log
  ├── celery_beat.log
  └── celery_flower.log
```

### 6.3 调试技巧

1. **查看任务执行进度**
   ```python
   task = Task.objects.get(id=task_id)
   print(task.task_status, task.message_status, task.fetch_layer_status)
   ```

2. **手动触发单个任务**
   ```python
   from trouble_shoot.tasks import fetch_changeset
   result = fetch_changeset(params, task_id)
   ```

3. **检查 Elasticsearch 连接**
   ```python
   from common.elasticsearch_tools import ESLog
   es = ESLog(task_id, "changeset")
   result = es.fetch_change_set_manager_log(messageId)
   ```

---

## 七、部署与运维

### 7.1 启动脚本

```bash
# 启动 Web 服务
sh script/server.sh -a start -e prod

# 启动 Celery Worker
nohup celery -A quality-platform-backend worker --loglevel=info > ./logs/celery_worker.log 2>&1 &

# 启动 Celery Beat（定时任务）
nohup celery -A quality-platform-backend beat -l INFO --scheduler django_celery_beat.schedulers:DatabaseScheduler > ./logs/celery_beat.log 2>&1 &

# 启动 Flower（监控）
nohup celery -A quality-platform-backend flower > ./logs/celery_flower.log 2>&1 &
```

### 7.2 配置文件

| 文件 | 用途 |
|------|------|
| `conf/quality_platform_backend.conf` | Nginx 生产环境配置 |
| `conf/quality_platform_backend_dev.conf` | Nginx 测试环境配置 |
| `conf/uwsgi.ini` | uWSGI 生产环境配置 |
| `conf/uwsgi_dev.ini` | uWSGI 测试环境配置 |
| `quality_platform_backend/envs/local_settings.py` | 本地数据库和 Celery 配置（需手动创建） |

### 7.3 环境变量要求

```python
# local_settings.py 示例
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'eval_platform',
        'USER': 'xxx',
        'PASSWORD': 'xxx',
        'HOST': 'xxx',
        'PORT': '3306',
    }
}

CELERY_BROKER_URL = 'redis://localhost:6379/1'  # prod 用 db 1
CELERY_RESULT_BACKEND = 'redis://localhost:6379/1'
```

---

## 八、扩展与优化建议

### 8.1 当前架构优势

✅ **异步处理**：Celery 任务链避免阻塞请求  
✅ **并行执行**：group 模式并发获取 message 和 layer 数据  
✅ **状态追踪**：细粒度的状态码便于问题定位  
✅ **数据持久化**：所有中间结果入库，支持重复查询  

### 8.2 潜在优化点

🔧 **任务监控**：集成 Prometheus + Grafana 监控 Celery 任务  
🔧 **缓存策略**：对重复查询结果使用 Redis 缓存  
🔧 **分页优化**：大数据量时使用游标分页替代 offset  
🔧 **错误告警**：任务失败时自动发送飞书/邮件通知  
🔧 **数据清理**：定期归档旧任务数据，减少数据库压力  

### 8.3 功能扩展方向

📌 **实时推送**：WebSocket 推送任务进度  
📌 **可视化分析**：集成图表展示 changeset 趋势  
📌 **智能诊断**：基于历史数据的问题根因分析  
📌 **导出功能**：支持 CSV/Excel 格式导出查询结果  

---

## 九、总结

Trouble Shoot 排查平台是一个设计精良的日志追踪系统，具有以下特点：

1. **模块化设计**：Changeset、Message、Layer、Session 各模块职责清晰
2. **异步架构**：充分利用 Celery 实现非阻塞处理
3. **状态完备**：每个环节都有明确的状态码和错误处理
4. **可扩展性**：易于添加新的数据源和分析维度

通过本解读文档，您应该能够：
- ✅ 理解整体架构和数据流向
- ✅ 掌握核心业务逻辑和执行流程
- ✅ 快速定位和排查常见问题
- ✅ 进行二次开发和功能扩展
