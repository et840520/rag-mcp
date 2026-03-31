#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minimal RAG MCP server (index + search only).
Use with gh copilot / VS Code Copilot Chat. Generation is handled by Copilot's cloud model.

Tools:
  - rag_index(rebuild=True, include:[str]|None, exclude:[str]|None,
              chunk_size=2000, overlap=200, max_file_mb=1.0,
              mode="full"|"git", git_base="origin/main")
  - rag_search(query:str, k=8)

Recommended chunk_size by file type:
  - Python/Java: 2500-3000 (preserve class/function integrity)
  - JavaScript: 2000 (preserve function/module integrity)  
  - Markdown: 1500 (preserve paragraph integrity)
  - JSON/YAML: 1000 (config files are typically shorter)

Env:
  RAG_ROOT    : repo root (default: cwd)
  INDEX_PATH  : index file path (default: <RAG_ROOT>/.rag/index.json)
  OLLAMA_HOST : http endpoint (default: http://127.0.0.1:11434)
  EMBED_MODEL : embedding model (default: nomic-embed-text)
"""
import os, json, uuid, math, fnmatch, subprocess
from pathlib import Path
from typing import List, Optional, Dict, Any
import requests
from fastmcp import FastMCP

RAG_ROOT    = Path(os.environ.get("RAG_ROOT", os.getcwd())).resolve()
INDEX_PATH  = Path(os.environ.get("INDEX_PATH", RAG_ROOT / ".rag" / "index.json")).resolve()
OLLAMA      = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")

DEFAULT_EXCLUDES = {
    ".git","node_modules",".venv",".mypy_cache",".pytest_cache",
    "build","dist","out",".idea",".vscode",".continue",".rag",".DS_Store",
    # Spring Boot specific excludes
    "target","bin",".gradle","gradle","logs","*.log","*.jar","*.war",
    ".mvn","mvnw","mvnw.cmd",".settings",".project",".classpath",
    "*.class","*.orig","*.tmp","*.swp","application-*.properties",
    "application-*.yml","application-*.yaml","*.pid"
}

def _ensure_dirs():
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)

def _embed(text: str) -> List[float]:
    r = requests.post(f"{OLLAMA}/api/embeddings",
                      json={"model": EMBED_MODEL, "input": text}, timeout=120)
    r.raise_for_status()
    j = r.json()
    return j.get("embedding") or (j.get("data") or [{}])[0].get("embedding")

def _cos(a: List[float], b: List[float]) -> float:
    dot = sum(x*y for x,y in zip(a,b))
    na = math.sqrt(sum(x*x for x in a)) or 1e-9
    nb = math.sqrt(sum(y*y for y in b)) or 1e-9
    return dot/(na*nb)

def _chunk_text(t: str, size=2000, overlap=200) -> List[str]:
    out, step, i, n = [], max(1, size-overlap), 0, len(t)
    while i < n:
        out.append(t[i:i+size]); i += step
    return out

def _match(p: Path, globs: List[str]) -> bool:
    s = str(p); return any(fnmatch.fnmatch(s, g) for g in globs)

def _skip(p: Path, exclude_globs: List[str]) -> bool:
    if set(p.parts) & DEFAULT_EXCLUDES: return True
    return _match(p, exclude_globs)

def _walk(root: Path, includes: List[str], excludes: List[str], max_mb: float) -> List[Path]:
    files = []
    for dp, dn, fn in os.walk(root):
        dp_path = Path(dp)
        if _skip(dp_path, excludes): continue
        for f in fn:
            p = dp_path / f
            if _skip(p, excludes): continue
            if includes and not _match(p, includes): continue
            try:
                if p.stat().st_size > max_mb*1024*1024: continue
                with open(p,"r",encoding="utf-8",errors="ignore") as fh: fh.read(128)
                files.append(p)
            except: pass
    return files

def _git_changed(root: Path, base: str) -> List[Path]:
    try:
        r = subprocess.run(
            ["git","-C",str(root),"diff","--name-only",base,"HEAD"],
            check=True, capture_output=True, text=True, timeout=30
        )
        out=[]
        for line in r.stdout.splitlines():
            p=(root/line.strip()).resolve()
            if p.exists(): out.append(p)
        return out
    except: return []

app = FastMCP("rag-mcp")

@app.tool(name="rag_index", description="(Re)build local RAG index (JSON)")
def rag_index(rebuild: bool = True,
              include: Optional[List[str]] = None,
              exclude: Optional[List[str]] = None,
              chunk_size: int = 2000,
              overlap: int = 200,
              max_file_mb: float = 1.0,
              mode: str = "full",            # "full" or "git"
              git_base: str = "origin/main"  # for mode="git"
              ) -> Dict[str, Any]:
    includes = include or []; excludes = exclude or []
    _ensure_dirs()
    index = {"root": str(RAG_ROOT), "chunks": []}
    if INDEX_PATH.exists() and not rebuild:
        try: index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        except: pass

    old_by_file = {}
    for ch in index.get("chunks", []):
        old_by_file.setdefault(ch["file"], []).append(ch)

    if mode == "git":
        candidates = _git_changed(RAG_ROOT, git_base)
        if not candidates: mode = "full"
    if mode == "full":
        candidates = _walk(RAG_ROOT, includes, excludes, max_file_mb)

    new_chunks = []; seen = set()
    for p in candidates:
        rel = str(p.relative_to(RAG_ROOT)); seen.add(rel)
        try: text = p.read_text(encoding="utf-8", errors="ignore")
        except: continue
        for c in _chunk_text(text, chunk_size, overlap):
            if not c.strip(): continue
            try:
                vec = _embed(c)
                new_chunks.append({"id": str(uuid.uuid4()), "file": rel, "text": c, "vec": vec})
            except: continue

    if mode == "git":
        retained = []
        for f, chunks in old_by_file.items():
            if f not in seen: retained.extend(chunks)
        index["chunks"] = retained + new_chunks
    else:
        index["chunks"] = new_chunks

    INDEX_PATH.write_text(json.dumps(index), encoding="utf-8")
    return {
        "ok": True,
        "root": str(RAG_ROOT),
        "index_path": str(INDEX_PATH),
        "mode": mode,
        "files_processed": len(seen) if seen else len(candidates),
        "chunks_total": len(index["chunks"]),
        "params": {
            "include": includes, "exclude": excludes,
            "chunk_size": chunk_size, "overlap": overlap,
            "max_file_mb": max_file_mb, "embed_model": EMBED_MODEL
        }
    }

@app.tool(name="rag_search", description="Semantic search over local index; return Top-K chunks")
def rag_search(query: str, k: int = 8) -> Dict[str, Any]:
    if not INDEX_PATH.exists(): return {"ok": False, "error": f"index not found: {INDEX_PATH}"}
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    chunks = data.get("chunks", [])
    if not chunks: return {"ok": False, "error": "index is empty"}

    qv = _embed(query)
    scored=[]
    for ch in chunks:
        try: scored.append((_cos(qv, ch["vec"]), ch))
        except: continue
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [{"score": float(s), "file": c["file"], "text": c["text"]} for s,c in scored[:max(1,k)]]
    return {"ok": True, "query": query, "k": k, "results": top, "index_path": str(INDEX_PATH)}

if __name__ == "__main__":
    app.run()
