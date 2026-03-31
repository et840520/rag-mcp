# 🗄️ SQL MCP Server 使用說明

這是一個資料庫操作的 MCP 伺服器，讓 **GitHub Copilot CLI** 或 **VS Code Copilot Chat** 可以安全地操作資料庫。

---

## 📦 安裝

```bash
# 基本安裝
pip install -r requirements.txt

# 安裝資料庫驅動（依需求選擇）
pip install mysql-connector-python  # MySQL支援
pip install psycopg2-binary         # PostgreSQL支援
pip install pyodbc                  # Microsoft SQL Server支援
pip install sqlite-utils            # SQLite增強功能
```

---

## ⚙️ 環境變數

- `SQL_DEFAULT_DB_TYPE`：預設資料庫類型（sqlite, mysql, postgresql, mssql）
- `SQL_DEFAULT_DB_PATH`：預設資料庫路徑/連接字串
- `SQL_MAX_ROWS`：查詢結果最大行數（預設：1000）
- `SQL_READONLY`：只讀模式，僅允許SELECT查詢（預設：False）

---

## 🚀 在 Copilot Chat 掛載

在 `settings.json` 或 `.vscode/mcp.json` 增加：

### VS Code settings.json
```jsonc
{
  "github.copilot.chat.mcpServers": {
    "sql": {
      "command": "python3",
      "args": ["/absolute/path/to/sql_mcp.py"],
      "env": {
        "SQL_DEFAULT_DB_TYPE": "sqlite",
        "SQL_DEFAULT_DB_PATH": "/path/to/your/database.db",
        "SQL_READONLY": "false"
      }
    }
  }
}
```

### .vscode/mcp.json
```json
{
  "inputs": [
    {
      "type": "promptString"
    }
  ],
  "servers": {
    "sql": {
      "command": "/path/to/project/.venv/bin/python",
      "args": ["/path/to/project/sql_mcp.py"],
      "env": {
        "SQL_DEFAULT_DB_TYPE": "sqlite",
        "SQL_DEFAULT_DB_PATH": "./test.db"
      }
    }
  }
}
```

### MSSQL mcp.json 範例

#### SQL Server 驗證
```json
{
  "inputs": [
    {
      "type": "promptString"
    }
  ],
  "servers": {
    "sql": {
      "command": "/path/to/project/.venv/bin/python",
      "args": ["/path/to/project/sql_mcp.py"],
      "env": {
        "SQL_DEFAULT_DB_TYPE": "mssql",
        "SQL_DEFAULT_DB_PATH": "server=localhost,1433;database=TestDB;user=sa;password=MyPassword123"
      }
    }
  }
}
```

#### Windows 驗證
```json
{
  "inputs": [
    {
      "type": "promptString"
    }
  ],
  "servers": {
    "sql": {
      "command": "/path/to/project/.venv/bin/python",
      "args": ["/path/to/project/sql_mcp.py"],
      "env": {
        "SQL_DEFAULT_DB_TYPE": "mssql",
        "SQL_DEFAULT_DB_PATH": "server=localhost\\SQLEXPRESS;database=TestDB;trusted_connection=yes"
      }
    }
  }
}
```

#### 多資料庫配置
```json
{
  "inputs": [
    {
      "type": "promptString"
    }
  ],
  "servers": {
    "sql-dev": {
      "command": "/path/to/project/.venv/bin/python",
      "args": ["/path/to/project/sql_mcp.py"],
      "env": {
        "SQL_DEFAULT_DB_TYPE": "sqlite",
        "SQL_DEFAULT_DB_PATH": "./dev.db",
        "SQL_READONLY": "false"
      }
    },
    "sql-prod": {
      "command": "/path/to/project/.venv/bin/python",
      "args": ["/path/to/project/sql_mcp.py"],
      "env": {
        "SQL_DEFAULT_DB_TYPE": "mssql",
        "SQL_DEFAULT_DB_PATH": "server=prod-server;database=ProductionDB;user=readonly_user;password=SecurePass123",
        "SQL_READONLY": "true",
        "SQL_MAX_ROWS": "500"
      }
    }
  }
}
```

---

## 🛠️ 可用工具

### 1. 連接資料庫
```bash
# 連接SQLite
@sql 連接到 ./database.db

# 連接MySQL
@sql 連接到MySQL: host=localhost, user=admin, password=secret, database=mydb

# 連接PostgreSQL  
@sql 連接到PostgreSQL: host=localhost, user=postgres, database=testdb

# 連接Microsoft SQL Server
@sql 連接到MSSQL: server=localhost, user=sa, password=MyPassword123, database=TestDB
```

### 2. 執行查詢
```bash
# 簡單查詢
@sql 查詢所有用戶：SELECT * FROM users LIMIT 10

# 參數化查詢
@sql 查詢特定用戶：SELECT * FROM users WHERE age > 25

# 統計查詢
@sql 統計每個部門的人數：SELECT department, COUNT(*) FROM employees GROUP BY department
```

### 3. 資料庫結構查詢
```bash
# 查看所有表格
@sql 顯示所有表格

# 查看表格結構
@sql 顯示users表格的結構

# 查看所有資料庫
@sql 顯示所有資料庫
```

---

## 🔧 實際使用範例

### 資料分析
```
使用者：@sql 分析銷售數據，找出最暢銷的產品類別
Copilot：我來幫您分析銷售數據...
        [執行 sql.query: SELECT category, SUM(sales) as total_sales FROM products GROUP BY category ORDER BY total_sales DESC LIMIT 10]
```

### 資料庫結構探索
```
使用者：@sql 這個資料庫有什麼表格？每個表格的用途是什麼？
Copilot：[執行 sql.get_tables 獲取表格列表]
        [執行 sql.get_table_schema 獲取各表結構]
        這個資料庫包含以下表格...
```

### 自動SQL生成
```
使用者：@sql 幫我寫一個查詢，找出最近30天註冊的活躍用戶
Copilot：[先查看表格結構]
        根據您的表格結構，我為您生成以下查詢...
```

---

## 🔒 安全功能

### 1. 只讀模式
```bash
# 設置只讀模式，只能執行SELECT查詢
export SQL_READONLY=true
```

### 2. 查詢限制
- 結果行數限制（預設1000行）
- 自動參數化查詢防止SQL注入
- 危險操作檢測

### 3. 連接管理
- 自動連接池管理
- 連接失效自動重連
- 安全的密碼處理

---

## 🎯 支援的資料庫

| 資料庫 | 驅動套件 | 連接範例 |
|--------|----------|----------|
| SQLite | 內建 | `{"db_type": "sqlite", "database": "./test.db"}` |
| MySQL | mysql-connector-python | `{"db_type": "mysql", "host": "localhost", "user": "admin", "password": "secret", "database": "mydb"}` |
| PostgreSQL | psycopg2-binary | `{"db_type": "postgresql", "host": "localhost", "user": "postgres", "database": "testdb"}` |
| Microsoft SQL Server | pyodbc | `{"db_type": "mssql", "server": "localhost", "user": "sa", "password": "MyPassword123", "database": "TestDB"}` |

### 🔧 Microsoft SQL Server 特殊設定

#### Windows 驗證
```json
{
  "db_type": "mssql",
  "server": "localhost\\SQLEXPRESS",
  "database": "TestDB"
}
```

#### SQL Server 驗證
```json
{
  "db_type": "mssql", 
  "server": "localhost,1433",
  "user": "sa",
  "password": "MyPassword123",
  "database": "TestDB",
  "driver": "ODBC Driver 17 for SQL Server"
}
```

#### 常見問題
- **驅動安裝**：需要安裝 Microsoft ODBC Driver
- **防火牆**：確保 SQL Server 端口開放
- **服務**：確保 SQL Server Browser 服務啟動
- **協議**：啟用 TCP/IP 協議

---

## 💡 使用建議

### 開發環境
```bash
# 使用SQLite進行快速測試
export SQL_DEFAULT_DB_TYPE=sqlite
export SQL_DEFAULT_DB_PATH=./dev.db
```

### 生產環境
```bash
# 啟用只讀模式進行資料分析
export SQL_READONLY=true
export SQL_MAX_ROWS=500
```

### 與RAG結合
```
使用者：@rag 查看資料庫相關的程式碼，然後 @sql 幫我分析銷售趨勢
```

---

👉 這樣您就可以讓 Copilot 直接操作資料庫，進行資料分析、結構探索、自動SQL生成等任務！