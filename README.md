# 🧩 RAG MCP Server 使用說明

這是一個以 **Python + Ollama** 實作的 RAG MCP 伺服器，可讓 **GitHub Copilot CLI (`gh c`)** 或 **VS Code Copilot Chat** 呼叫來進行 **語意檢索 (semantic search)** 與 **RAG 問答**。

---

## 📦 安裝

```bash
# 建立虛擬環境
python3 -m venv .venv && source .venv/bin/activate

# 安裝相依套件
pip install -r requirements.txt

# 預先拉取所需模型
ollama pull nomic-embed-text
```
> 本機只需要 **embedding 模型**，生成交給 GitHub Copilot 的雲端模型即可。

---

## 🧪 測試

### 1. 直接執行測試
```bash
# 確保虛擬環境已啟動
source .venv/bin/activate

# 直接執行程式（會進入stdio模式）
python3 rag_mcp.py

# 測試輸入（JSON格式）
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

### 2. 使用MCP Inspector測試
```bash
# 安裝MCP Inspector
npm install -g @modelcontextprotocol/inspector

# 啟動Inspector測試介面
mcp-inspector python3 /absolute/path/to/rag_mcp.py
```
然後在瀏覽器開啟 `http://localhost:5173` 進行互動式測試。

### 3. 命令行快速測試
```bash
# 測試工具列表
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | python3 rag_mcp.py

# 測試建立索引（小chunk，適合文檔）
echo '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"rag.index","arguments":{"mode":"full","chunk_size":1500,"overlap":150,"include":["*.md"],"exclude":[]}}}' | python3 rag_mcp.py

# 測試建立索引（大chunk，適合程式碼）
echo '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"rag.index","arguments":{"mode":"full","chunk_size":2500,"overlap":250,"include":["*.py"],"exclude":[]}}}' | python3 rag_mcp.py

# 測試搜尋
echo '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"rag.search","arguments":{"query":"README","k":3}}}' | python3 rag_mcp.py
```

### 4. 動態測試不同Chunk大小
```bash
# 比較測試：小vs大chunk效果
echo '測試小chunk (1000):'
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"rag.index","arguments":{"chunk_size":1000,"overlap":100,"include":["*.py"]}}}' | python3 rag_mcp.py

echo '測試大chunk (2500):'
echo '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"rag.index","arguments":{"chunk_size":2500,"overlap":250,"include":["*.py"]}}}' | python3 rag_mcp.py

# 然後用相同查詢測試搜尋效果
echo '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"rag.search","arguments":{"query":"FastMCP","k":3}}}' | python3 rag_mcp.py
```

---

## ⚙️ 環境變數

- `RAG_ROOT`：專案根目錄（預設：當前工作目錄）  
- `INDEX_PATH`：索引檔路徑（預設：`<RAG_ROOT>/.rag/index.json`）  
- `OLLAMA_HOST`：Ollama API 位址（預設：`http://127.0.0.1:11434`）  
- `EMBED_MODEL`：embedding 模型（預設：`nomic-embed-text`）  

---

## 🚀 在 gh copilot 掛載 MCP Server

1. 啟動 `gh copilot`  
2. 輸入 `/mcp add`  
   - **Name**: `rag`  
   - **Command**: `python3`  
   - **Args**: `/path/to/project/rag_mcp.py`  
   - **Env**:  
     ```bash
     RAG_ROOT=/path/to/your/repo
     OLLAMA_HOST=http://127.0.0.1:11434
     ```

3. 確認載入成功  
   ```bash
   /mcp list
   ```

---

## 🛠️ 可用工具

### 1. 建立/重建索引
```bash
/mcp call rag rag.index {"mode":"full","include":["src/**"],"exclude":["**/node_modules/**"]}
```
- `mode: "full"` → 全量索引  
- `mode: "git"`  → 只索引 `git diff` 變動檔（需設 `git_base`）  

### 2. 語意檢索
```bash
/mcp call rag rag.search {"query":"GET /api/orders 驗證流程","k":8}
```
回傳 Top-K 相關片段（檔案、內容、分數）。

---

## 💡 VS Code Copilot Chat 掛載（選用）

在 `settings.json` 增加：
```jsonc
{
  "github.copilot.chat.mcpServers": {
    "rag": {
      "command": "python3",
      "args": ["/path/to/project/rag_mcp.py"],
      "env": {
        "RAG_ROOT": "/path/to/your/repo",
        "OLLAMA_HOST": "http://127.0.0.1:11434"
      }
    }
  }
}
```

---

## 🔑 使用建議

### 📏 **動態Chunk設定（建議）**

| 語言/類型 | Chunk大小 | Overlap | 說明 |
|----------|----------|---------|------|
| Python   | 2500     | 250     | 保持類別和函數完整 |
| Java     | 3000     | 300     | 保持類別定義完整 |
| JavaScript | 2000   | 200     | 保持函數和模組完整 |
| Markdown | 1500     | 150     | 保持段落完整 |
| JSON/YAML | 1000    | 100     | 配置檔通常較短 |

### 🛠️ **分類建立索引範例**
```bash
# 針對大型程式碼檔案
/mcp call rag rag.index {"chunk_size":3000,"overlap":300,"include":["src/**/*.java","**/*.py"],"mode":"full"}

# 針對文檔
/mcp call rag rag.index {"chunk_size":1500,"overlap":150,"include":["docs/**/*.md","README.md"],"mode":"full"}

# 針對配置檔
/mcp call rag rag.index {"chunk_size":1000,"overlap":100,"include":["*.json","*.yml","*.yaml"],"mode":"full"}

# 一次性建立（混合大小，推薦）
/mcp call rag rag.index {"chunk_size":2000,"overlap":200,"include":["**/*"],"exclude":["**/node_modules/**",".git/**"],"mode":"full"}
```

### 📊 **其他建議**
- **Top-K**：6–10，視問題廣度調整  
- **排除目錄**：`.git/`, `node_modules/`, `build/`, `dist/`, `.rag/`  
- **模型選擇**：`nomic-embed-text` → 輕快且足夠  

---

👉 用這個 workflow，你可以在 gh copilot 直接下指令：  
「**先呼叫 rag.search 找到相關片段，再依片段產 PR 或單元測試**」，就能把 **RAG 檢索** 融入日常開發流程。
