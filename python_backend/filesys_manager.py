"""Compatibility entry point for the existing UnderTone import path."""

try:
    from .memory_rag import FileSysManager, get_context, update_memories
except ImportError:
    from memory_rag import FileSysManager, get_context, update_memories

__all__ = ["FileSysManager", "get_context", "update_memories"]
