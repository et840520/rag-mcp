# MCP Server + 向量資料庫 + Copilot 整合設計說明

## 🎯 1. 設計目標

讓 GitHub Copilot 能透過自建 **MCP Server** 連接 **向量資料庫**，安全且高效地取得長上下文知識。  
Copilot 不直接載入整份文件，而是透過 MCP 工具取得「壓縮過的、語義相關」內容片段。

---

## 🧱 2. 三層架構

### 1️⃣ IDE / Copilot 層
- 使用者在 IDE 中提出自然語言或程式需求。
- Copilot 透過 MCP Protocol 呼叫自訂工具（Tools）。
- 僅使用摘要與片段，不保留大量上下文。

### 2️⃣ MCP Server 層
- 負責 **長上下文壓縮與智能檢索**。
- 提供以下工具：
  - `search()` → 混合檢索（向量 + 關鍵字）
  - `rerank()` → 交叉編碼器重新排序
  - `summarize()` → Map→Reduce 或 Refine 摘要
  - `fetch_chunk()` → 精準抓取原文片段
  - `cite()` → 回傳可追溯來源
  - `session_memorize()` / `session_recall()` → 管理上下文記憶
- 控制 token 預算（單次約 2–8k tokens）。

### 3️⃣ 資料層
- **向量資料庫**：pgvector、Milvus 或 Weaviate，用於語義搜尋。
- **原始內容儲存**：程式碼、文件、PDF 等。
- **摘要索引層**：多層摘要（段落 → 檔案 → 模組），離線生成。

---

## ⚙️ 3. 資料流設計

1️⃣ 使用者發出請求 → Copilot 呼叫 `search()`  
2️⃣ MCP Server 在向量資料庫中進行語義檢索（BM25 + 向量混合）。  
3️⃣ 執行 `rerank()` 重新排序結果。  
4️⃣ 執行 `summarize()` 壓縮成高密度摘要。  
5️⃣ 若超出 token 預算 → 進入壓縮迴圈（Refine 模式）。  
6️⃣ Copilot 檢查是否足夠：
   - 不足 → 呼叫 `fetch_chunk()` 取更細片段。  
   - 需要來源 → 呼叫 `cite()`。  
7️⃣ MCP Server 使用 `session_memorize()` 儲存摘要，方便下次直接 `session_recall()`。

---

## 🧩 4. 核心策略

| 類別 | 策略 | 目的 |
|------|------|------|
| **檢索** | 向量 + 關鍵字混合 | 提高召回率與精確度 |
| **重排 (Re-rank)** | Cross-Encoder 模型 | 提升語義排序準確性 |
| **摘要 (Summarize)** | Map→Reduce / Refine | 保留語義完整又不超 token |
| **上下文控制** | session 記憶 + token 預算 | 防止 Copilot 爆窗 |
| **可追溯性** | docId@line-range | 讓 Copilot 能回溯原文 |
| **預先索引** | 離線摘要生成 | 提升效能、支援多層 RAG |

---

## 🧠 5. 設計理念

- **Copilot 是推理前端，不是資料中心。**  
  → 不應保存大量內容，只需「即需即取」。

- **MCP Server 是語義閘道。**  
  → 負責壓縮、檢索、過濾、控制 token。

- **向量庫是長期記憶系統。**  
  → 負責儲存與搜尋，不負責重組語義。

---

## 🔁 6. 呼叫順序

```
Copilot → search() → rerank() → summarize()
        ↳ （若不足）fetch_chunk()
        ↳ （若需引用）cite()
        ↳ （回合結束）session_memorize()
```

每一步都僅傳遞小量資料，形成「可追蹤、可控制」的對話式 RAG 流程。

---

## 🧭 7. 成果

✅ 支援長上下文（可跨數十萬 tokens）  
✅ 低延遲（小步傳輸）  
✅ 多輪語義記憶（session memory）  
✅ 高安全性（Copilot 不直接接觸私有資料）  
✅ 完整可追溯性（來源座標與引用）

---

## 🗺️ 8. 流程概覽（Mermaid）

```mermaid
flowchart LR
  subgraph IDE_Copilot ["IDE 與 Copilot"]
    ide_ask[提出問題 / 任務]
    ide_ok{是否足夠完成？}
    ide_out[產出回覆 / 程式碼]
    ide_memw[寫入會話摘要]
  end

  subgraph MCP_Server ["MCP Server 工具"]
    m_memr[session_recall]
    m_s1[search]
    m_s2[rerank]
    m_s3[summarize]
    m_bud{超出 token 預算？}
    m_fc[fetch_chunk]
    m_cit[cite]
  end

  subgraph Data_Layer ["資料層"]
    d_idx[摘要索引（離線建立）]
    d_vdb[向量資料庫]
    d_src[原始內容 / 程式碼庫]
  end

  ide_ask --> m_memr --> m_s1
  ide_ask --> m_s1
  m_s1 --> d_vdb --> m_s1
  m_s1 --> m_s2 --> m_s3 --> m_bud
  m_bud -- 否 --> ide_out
  m_bud -- 是 --> m_s3
  ide_out --> ide_ok
  ide_ok -- 否，需要原文片段 --> m_fc --> d_src --> m_fc --> ide_out
  ide_out -. 需要來源 .-> m_cit -. 回傳來源 .-> ide_out
  ide_out --> ide_memw
  d_idx -. 建立索引 .- d_vdb
  d_idx -. 行號/位移對應 .- d_src
```

---

*UTF-8 編碼，可直接用於 README.md 或文件說明。*
