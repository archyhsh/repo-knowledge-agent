# 系统架构说明书 (Architecture) - Repo-wide Code Investigator

## 1. 核心设计哲学 (Design Philosophy)
本系统采用 **“受限导航 (Constrained Navigation)”** 架构，将 LLM 从“自由创作者”转变为“地图导航员”。
*   **确定性优先**：所有推理路径必须锚定物理节点（文件/行号）。
*   **按需深入**：通过骨架化（Skeletonization）在广度上导航，通过 JIT 解析在深度上溯源。
*   **架构感知**：利用拓扑权重（入度）引导 Agent 避开噪音，直击架构中枢。

---

## 2. 索引策略 (Indexing Strategy)

### 2.1 两阶段分层索引 (Tiered Indexing)
*   **Layer 1: 符号地图 (Symbol Map) - [离线/首扫]**
    *   **提取内容**：类/函数签名、Docstring、装饰器、入度/出度统计。
    *   **特性**：支持目录前缀扫描（Prefix Scan）；不存储函数体；解析速度快（万级文件/分钟）。
*   **Layer 2: JIT 深度切片 (On-demand JIT) - [在线/按需]**
    *   **触发**：当 Agent 触达 `opaque` 边或显式请求 `escalate` 时。
    *   **颗粒度**：严格限制在“单函数定义”级别。

### 2.2 增量更新 (Incremental Updates)
*   **签名哈希 (Signature Hash)**：仅在函数签名（名称/参数/返回类型）变动时更新 Neo4j 拓扑。
*   **内容变动**：若仅函数体变动，仅刷新 Layer 2 语义向量，保持图关系稳定。

---

## 3. 推理流转逻辑 (LangGraph Flow)

```mermaid
graph TD
    START((开始)) --> Router[Router Agent: 意图审计]
    Router -->|拒绝| REJECT[返回边界提示]
    Router -->|接受| Seed[Seed Finder: 向量搜索 + 拓扑权重重排]
    
    Seed --> Investigator[Investigator Node: 骨架化观测]
    
    subgraph "调查循环 (Investigator Loop)"
        Investigator --> CheckMode{保守模式检查?}
        CheckMode -->|开启| GraphOnly[Strict Graph: 仅执行物理回溯工具]
        CheckMode -->|关闭| Hybrid[Hybrid: 允许语义跳转搜索工具]
        
        GraphOnly & Hybrid --> Read[Skeleton Reader: 邻居签名获取]
        Read --> Decide{决策: 下一步方向}
        
        Decide -->|发现动态/复杂逻辑| Escalate[Escalation: 触发 L2 JIT 全量解析]
        Decide -->|符号明确| Step[执行物理回溯/跳转动作]
        
        Escalate & Step --> Validator[Validator: 证据锚定与死循环检查]
        Validator -->|未闭环| Investigator
    end
    
    Validator -->|达成证据链| Synthesizer[Synthesizer: 证据合成与报告生成]
    Synthesizer --> END((结束))
```

### 3.1 核心节点规范
*   **Router**: 采用双级审计（嵌入匹配 + 极小模型判定），确保 0 Token 拦截非边界问题。
*   **Investigator**: 状态机维护者。只接收“骨架视图”作为观测输入。
*   **Validator (硬编码)**：纯函数校验。确保 `file_path:line_number` 有效，且路径不包含死循环。

---

## 4. 工程硬约束 (Engineering Hard Constraints)

### 4.1 逻辑升级协议 (Escalation Protocol)
*   **信号触发**：索引阶段预标注的 `opaque` 标签（动态派发、高阶函数、反射）。
*   **JIT 约束**：单次解析耗时 < 1.5s，仅提取目标函数代码块，禁止预加载全文。
*   **摘要化**：JIT 结果由 LLM 生成短摘要并缓存，后续推理复用摘要以节省 Token。

### 4.2 Token 预算分配 (16k 窗口模型)
*   **Skeleton Map (60%)**: 路径节点及关键邻居的签名。
*   **JIT Fragments (30%)**: 关键节点的代码实现或逻辑摘要。
*   **Guide/Prompt (10%)**: 任务指令。
*   **动态剪枝**：当上下文 > 12k 时，自动将距离焦点 > 3 跳的旧代码块压缩为摘要。

---

## 5. 交付物规范 (Deliverables)

### 5.1 证据链时序图 (Mermaid)
*   **要求**：每一跳必须标注跳转类型（物理/语义/升级），并附带一句关键逻辑说明。
*   **格式**：`A(file_A:line) -- calls --> B(file_B:line) [Logic: Inventory Check]`。

### 5.2 确定性报告
*   **结构**：[问题意图] -> [核心证据路径树] -> [骨架化代码引用] -> [重构建议/影响范围]。
