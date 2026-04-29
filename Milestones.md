# 项目里程碑 (Milestones) - Repo-wide Code Investigator (V3)

## 阶段 1: 符号地图与增量维护底座 (Week 1)
*   **目标**: 完成高性能 Layer 1 索引，支持子系统调查。
*   **核心任务**:
    - 开发支持 **分片扫描 (Prefix Scan)** 的符号提取器。
    - 实现 **Signature Hash** 增量判别逻辑。
    - 构建 Neo4j 入度权重计算模型。
*   **可交付物**: `Indexer Core`, `Incremental Manager`, `Topology Scorer`。
*   **验收标准**: 1w 函数符号提取 < 3min，增量更新单个函数延迟 < 1s。

## 阶段 2: 导航决策与保守模式推理 (Week 2)
*   **目标**: 跑通基于“骨架化视图”的确定性导航。
*   **核心任务**:
    - 开发 **LangGraph 调查员节点** 及其状态机。
    - 实现 **保守模式 (Conservative Mode)** 隔离逻辑。
    - 编写 `get_skeleton_neighbors` 工具（基于签名 + Docstring）。
*   **可交付物**: `Investigator Graph`, `Navigation Tools`。
*   **验收标准**: Agent 能够仅凭骨架签名在 3 层内准确定位目标符号。

## 阶段 3: JIT 升级协议与逻辑压缩 (Week 3)
*   **目标**: 解决复杂逻辑下的“细节丢失”问题。
*   **核心任务**:
    - 实现 **逻辑升级协议 (Escalation)**：自动识别 `opaque` 标签并触发全量解析。
    - 开发 **函数级 JIT 切片模块**。
    - 实现 **逻辑摘要缓存 (Summary Cache)** 机制。
*   **可交付物**: `JIT Engine`, `Summary Generator`。
*   **验收标准**: 单步 JIT 延迟 < 1.5s，生成摘要后的 Token 节省率 > 50%。

## 阶段 4: Token 守卫与 P0 证据链可视化 (Week 4)
*   **目标**: 确保系统在大规模回溯下的稳定性与可解释性。
*   **核心任务**:
    - 实现 **16k Token 预算分配** 与动态修剪算法。
    - 开发 **P0 证据链可视化模块** (Mermaid 时序图)。
    - 完成 **Gold Dataset 基准测试**。
*   **可交付物**: `Token Guard`, `Visualizer`, `Eval Report`。
*   **验收标准**: 基准测试路径召回率 > 90%，证据真实性 100%。
