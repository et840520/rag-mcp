#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SQL MCP Server for database operations.
Use with GitHub Copilot CLI or VS Code Copilot Chat.

Tools:
  - sql_connect(db_type, **connection_params)
  - sql_query(query, params=None)
  - sql_get_tables()
  - sql_get_table_schema(table_name)
  - sql_get_databases()

Supported databases:
  - SQLite
  - MySQL
  - PostgreSQL
  - Microsoft SQL Server

Environment variables:
  SQL_DEFAULT_DB_TYPE : default database type (sqlite, mysql, postgresql)
  SQL_DEFAULT_DB_PATH : default database path/connection string
  SQL_MAX_ROWS       : maximum rows to return (default: 1000)
  SQL_READONLY       : if True, only allow SELECT queries (default: False)
"""

import os
import json
import sqlite3
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
from contextlib import contextmanager

from fastmcp import FastMCP

# Configuration
DEFAULT_DB_TYPE = os.environ.get("SQL_DEFAULT_DB_TYPE", "sqlite")
DEFAULT_DB_PATH = os.environ.get("SQL_DEFAULT_DB_PATH", "")
MAX_ROWS = int(os.environ.get("SQL_MAX_ROWS", "1000"))
READONLY = os.environ.get("SQL_READONLY", "False").lower() == "true"

# Database connection storage
_connections = {}
_current_connection = None

app = FastMCP("sql-mcp")

class DatabaseError(Exception):
    """Database operation error"""
    pass

def _get_connection_key(db_type: str, **params) -> str:
    """Generate a unique key for database connection"""
    key_parts = [db_type]
    for key, value in sorted(params.items()):
        if key not in ['password']:  # Don't include password in key
            key_parts.append(f"{key}={value}")
    return "|".join(key_parts)

@contextmanager
def _get_db_connection(db_type: str, **params):
    """Get or create database connection"""
    global _current_connection
    
    connection_key = _get_connection_key(db_type, **params)
    
    if connection_key in _connections:
        conn = _connections[connection_key]
        try:
            # Test connection
            if db_type == "sqlite":
                conn.execute("SELECT 1")
            else:
                conn.ping(reconnect=True)
            yield conn
            return
        except:
            # Connection is dead, remove it
            del _connections[connection_key]
    
    # Create new connection
    try:
        if db_type == "sqlite":
            db_path = params.get("database", params.get("path", ":memory:"))
            if db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
        
        elif db_type == "mysql":
            import mysql.connector
            conn = mysql.connector.connect(
                host=params.get("host", "localhost"),
                port=params.get("port", 3306),
                user=params.get("user", params.get("username")),
                password=params.get("password", ""),
                database=params.get("database", ""),
                autocommit=True
            )
        
        elif db_type == "postgresql":
            import psycopg2
            from psycopg2.extras import RealDictCursor
            conn = psycopg2.connect(
                host=params.get("host", "localhost"),
                port=params.get("port", 5432),
                user=params.get("user", params.get("username")),
                password=params.get("password", ""),
                database=params.get("database", "postgres")
            )
            conn.autocommit = True
        
        elif db_type == "mssql":
            try:
                import pyodbc
                use_pyodbc = True
            except ImportError:
                try:
                    import pymssql
                    use_pyodbc = False
                except ImportError:
                    raise DatabaseError("Neither pyodbc nor pymssql is available. Please install one of them.")
            
            # Build connection parameters
            server = params.get("server", params.get("host", "localhost"))
            port = params.get("port", 1433)
            database = params.get("database", "master")
            username = params.get("user", params.get("username"))
            password = params.get("password", "")
            
            if use_pyodbc:
                # Use pyodbc (requires ODBC driver)
                driver = params.get("driver", "ODBC Driver 17 for SQL Server")
                
                # Handle Azure SQL Database connection string format
                if "database.windows.net" in server:
                    # Azure SQL Database
                    conn_str = f"DRIVER={{{driver}}};SERVER={server}"
                    if port:
                        conn_str += f",{port}"
                    conn_str += f";DATABASE={database};UID={username};PWD={password};Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
                elif username and password:
                    # SQL Server authentication
                    conn_str = f"DRIVER={{{driver}}};SERVER={server}"
                    if port:
                        conn_str += f",{port}"
                    conn_str += f";DATABASE={database};UID={username};PWD={password}"
                else:
                    # Windows authentication
                    conn_str = f"DRIVER={{{driver}}};SERVER={server}"
                    if port:
                        conn_str += f",{port}"
                    conn_str += f";DATABASE={database};Trusted_Connection=yes"
                
                conn = pyodbc.connect(conn_str)
                conn.autocommit = True
            else:
                # Use pymssql (pure Python, no ODBC needed)
                conn = pymssql.connect(
                    server=server,
                    port=int(port) if port else 1433,
                    user=username,
                    password=password,
                    database=database,
                    autocommit=True
                )
        
        else:
            raise DatabaseError(f"Unsupported database type: {db_type}")
        
        _connections[connection_key] = conn
        _current_connection = connection_key
        yield conn
        
    except ImportError as e:
        raise DatabaseError(f"Missing database driver for {db_type}: {e}")
    except Exception as e:
        raise DatabaseError(f"Failed to connect to {db_type}: {e}")

def _is_safe_query(query: str) -> bool:
    """Check if query is safe (only SELECT statements when in readonly mode)"""
    if not READONLY:
        return True
    
    # Remove comments and normalize whitespace
    clean_query = re.sub(r'--.*?\n|/\*.*?\*/', '', query, flags=re.DOTALL)
    clean_query = ' '.join(clean_query.split()).strip().upper()
    
    # Check if it starts with SELECT
    if clean_query.startswith('SELECT') or clean_query.startswith('WITH'):
        return True
    
    # Allow SHOW, DESCRIBE, EXPLAIN for database introspection
    safe_commands = ['SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN', 'PRAGMA']
    return any(clean_query.startswith(cmd) for cmd in safe_commands)

def _execute_query(conn, query: str, params: Optional[List] = None, db_type: str = "sqlite") -> Dict[str, Any]:
    """Execute SQL query and return results"""
    try:
        if db_type == "sqlite":
            cursor = conn.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith(('SELECT', 'WITH', 'PRAGMA', 'EXPLAIN')):
                rows = cursor.fetchmany(MAX_ROWS + 1)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                
                if len(rows) > MAX_ROWS:
                    return {
                        "success": True,
                        "columns": columns,
                        "rows": [dict(row) for row in rows[:MAX_ROWS]],
                        "row_count": len(rows) - 1,
                        "truncated": True,
                        "message": f"Results truncated to {MAX_ROWS} rows"
                    }
                else:
                    return {
                        "success": True,
                        "columns": columns,
                        "rows": [dict(row) for row in rows],
                        "row_count": len(rows),
                        "truncated": False
                    }
            else:
                return {
                    "success": True,
                    "rows_affected": cursor.rowcount,
                    "message": "Query executed successfully"
                }
        
        elif db_type in ["mysql", "postgresql", "mssql"]:
            if db_type == "mysql":
                cursor = conn.cursor(dictionary=True)
            elif db_type == "postgresql":
                import psycopg2.extras
                cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            elif db_type == "mssql":
                cursor = conn.cursor()
                # Check if using pymssql (has as_dict parameter)
                use_pymssql = hasattr(cursor, 'as_dict')
                if use_pymssql:
                    cursor.as_dict = True
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith(('SELECT', 'WITH', 'SHOW', 'DESCRIBE', 'EXPLAIN')):
                rows = cursor.fetchmany(MAX_ROWS + 1)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                
                # Convert rows to dictionaries for consistency
                if db_type == "mssql":
                    # Check if using pymssql (returns dict directly when as_dict=True)
                    if not isinstance(rows[0] if rows else {}, dict):
                        rows = [dict(zip(columns, row)) for row in rows]
                
                if len(rows) > MAX_ROWS:
                    return {
                        "success": True,
                        "columns": columns,
                        "rows": rows[:MAX_ROWS],
                        "row_count": len(rows) - 1,
                        "truncated": True,
                        "message": f"Results truncated to {MAX_ROWS} rows"
                    }
                else:
                    return {
                        "success": True,
                        "columns": columns,
                        "rows": rows,
                        "row_count": len(rows),
                        "truncated": False
                    }
            else:
                return {
                    "success": True,
                    "rows_affected": cursor.rowcount,
                    "message": "Query executed successfully"
                }
                
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

@app.tool(name="sql_connect", description="Connect to a database")
def sql_connect(
    db_type: str = DEFAULT_DB_TYPE,
    server: str = "",
    host: str = "",
    port: int = 0,
    database: str = "",
    user: str = "",
    username: str = "",
    password: str = "",
    driver: str = ""
) -> Dict[str, Any]:
    """Connect to database"""
    try:
        # Build connection params
        conn_params = {}
        if server or host:
            conn_params["server"] = server or host
        if port:
            conn_params["port"] = port
        if database:
            conn_params["database"] = database
        if user or username:
            conn_params["user"] = user or username
        if password:
            conn_params["password"] = password
        if driver:
            conn_params["driver"] = driver
            
        # Parse from DEFAULT_DB_PATH if no params provided
        if not conn_params and DEFAULT_DB_PATH:
            for param in DEFAULT_DB_PATH.split(';'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    conn_params[key] = value
        
        with _get_db_connection(db_type, **conn_params) as conn:
            return {
                "success": True,
                "db_type": db_type,
                "message": f"Connected to {db_type} database",
                "readonly": READONLY
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

@app.tool(name="sql_query", description="Execute SQL query")
def sql_query(
    query: str, 
    params: Optional[str] = None,
    db_type: str = DEFAULT_DB_TYPE,
    server: str = "",
    host: str = "",
    port: int = 0,
    database: str = "",
    user: str = "",
    username: str = "",
    password: str = "",
    driver: str = ""
) -> Dict[str, Any]:
    """Execute SQL query"""
    
    # Safety check
    if not _is_safe_query(query):
        return {
            "success": False,
            "error": "Only SELECT queries are allowed in readonly mode",
            "error_type": "SecurityError"
        }
    
    try:
        # Parse params if provided as string
        param_list = None
        if params:
            try:
                import json
                param_list = json.loads(params) if isinstance(params, str) else params
            except:
                param_list = [params]
        
        # Build connection params
        conn_params = {}
        if server or host:
            conn_params["server"] = server or host
        if port:
            conn_params["port"] = port  
        if database:
            conn_params["database"] = database
        if user or username:
            conn_params["user"] = user or username
        if password:
            conn_params["password"] = password
        if driver:
            conn_params["driver"] = driver
            
        # Parse from DEFAULT_DB_PATH if no params provided
        if not conn_params and DEFAULT_DB_PATH:
            for param in DEFAULT_DB_PATH.split(';'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    conn_params[key] = value
        
        with _get_db_connection(db_type, **conn_params) as conn:
            return _execute_query(conn, query, param_list, db_type)
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

@app.tool(name="sql_get_tables", description="Get list of tables in database")
def sql_get_tables(
    db_type: str = DEFAULT_DB_TYPE, 
    database: str = "",
    server: str = "",
    host: str = "",
    port: int = 0,
    user: str = "",
    username: str = "",
    password: str = "",
    driver: str = ""
) -> Dict[str, Any]:
    """Get list of tables"""
    try:
        # Build connection params
        conn_params = {}
        if server or host:
            conn_params["server"] = server or host
        if port:
            conn_params["port"] = port
        if database:
            conn_params["database"] = database
        if user or username:
            conn_params["user"] = user or username
        if password:
            conn_params["password"] = password
        if driver:
            conn_params["driver"] = driver
            
        # Parse from DEFAULT_DB_PATH if no params provided
        if not conn_params and DEFAULT_DB_PATH:
            for param in DEFAULT_DB_PATH.split(';'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    conn_params[key] = value
        
        with _get_db_connection(db_type, **conn_params) as conn:
            if db_type == "sqlite":
                query = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            elif db_type == "mysql":
                query = "SHOW TABLES"
            elif db_type == "postgresql":
                query = "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
            elif db_type == "mssql":
                query = "SELECT name FROM sys.tables ORDER BY name"
            
            result = _execute_query(conn, query, db_type=db_type)
            if result["success"]:
                # Normalize table names
                if db_type == "sqlite":
                    tables = [row["name"] for row in result["rows"]]
                elif db_type == "mysql":
                    tables = [list(row.values())[0] for row in result["rows"]]
                elif db_type == "postgresql":
                    tables = [row["tablename"] for row in result["rows"]]
                elif db_type == "mssql":
                    tables = [row["name"] for row in result["rows"]]
                
                return {
                    "success": True,
                    "tables": tables,
                    "count": len(tables)
                }
            return result
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

@app.tool(name="sql_get_table_schema", description="Get table schema information")
def sql_get_table_schema(
    table_name: str, 
    db_type: str = DEFAULT_DB_TYPE, 
    database: str = "",
    server: str = "",
    host: str = "",
    port: int = 0,
    user: str = "",
    username: str = "",
    password: str = "",
    driver: str = ""
) -> Dict[str, Any]:
    """Get table schema"""
    try:
        # Build connection params
        conn_params = {}
        if server or host:
            conn_params["server"] = server or host
        if port:
            conn_params["port"] = port
        if database:
            conn_params["database"] = database
        if user or username:
            conn_params["user"] = user or username
        if password:
            conn_params["password"] = password
        if driver:
            conn_params["driver"] = driver
            
        # Parse from DEFAULT_DB_PATH if no params provided
        if not conn_params and DEFAULT_DB_PATH:
            for param in DEFAULT_DB_PATH.split(';'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    conn_params[key] = value
        
        with _get_db_connection(db_type, **conn_params) as conn:
            if db_type == "sqlite":
                query = f"PRAGMA table_info({table_name})"
            elif db_type == "mysql":
                query = f"DESCRIBE {table_name}"
            elif db_type == "postgresql":
                query = """
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns 
                WHERE table_name = %s
                ORDER BY ordinal_position
                """
            elif db_type == "mssql":
                query = """
                SELECT 
                    COLUMN_NAME as column_name,
                    DATA_TYPE as data_type,
                    IS_NULLABLE as is_nullable,
                    COLUMN_DEFAULT as column_default
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_NAME = ?
                ORDER BY ORDINAL_POSITION
                """
            
            if db_type == "postgresql":
                result = _execute_query(conn, query, [table_name], db_type=db_type)
            elif db_type == "mssql":
                result = _execute_query(conn, query, [table_name], db_type=db_type)
            else:
                result = _execute_query(conn, query, db_type=db_type)
            
            return result
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

@app.tool(name="sql_get_databases", description="Get list of databases")
def sql_get_databases(
    db_type: str = DEFAULT_DB_TYPE,
    server: str = "",
    host: str = "",
    port: int = 0,
    user: str = "",
    username: str = "",
    password: str = "",
    driver: str = ""
) -> Dict[str, Any]:
    """Get list of databases"""
    try:
        # Build connection params
        conn_params = {}
        if server or host:
            conn_params["server"] = server or host
        if port:
            conn_params["port"] = port
        if user or username:
            conn_params["user"] = user or username
        if password:
            conn_params["password"] = password
        if driver:
            conn_params["driver"] = driver
            
        # Parse from DEFAULT_DB_PATH if no params provided  
        if not conn_params and DEFAULT_DB_PATH:
            for param in DEFAULT_DB_PATH.split(';'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    conn_params[key] = value
        
        with _get_db_connection(db_type, **conn_params) as conn:
            if db_type == "sqlite":
                return {
                    "success": True,
                    "databases": ["main"],
                    "message": "SQLite uses single database file"
                }
            elif db_type == "mysql":
                query = "SHOW DATABASES"
            elif db_type == "postgresql":
                query = "SELECT datname FROM pg_database WHERE datistemplate = false ORDER BY datname"
            elif db_type == "mssql":
                query = "SELECT name FROM sys.databases WHERE database_id > 4 ORDER BY name"  # Exclude system databases
            
            result = _execute_query(conn, query, db_type=db_type)
            if result["success"]:
                if db_type == "mysql":
                    databases = [list(row.values())[0] for row in result["rows"]]
                elif db_type == "postgresql":
                    databases = [row["datname"] for row in result["rows"]]
                elif db_type == "mssql":
                    databases = [row["name"] for row in result["rows"]]
                
                return {
                    "success": True,
                    "databases": databases,
                    "count": len(databases)
                }
            return result
            
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

if __name__ == "__main__":
    app.run()