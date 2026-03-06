"""
缓存工具模块
提供简单内存缓存功能
"""
import time
import hashlib
import json
from typing import Any, Optional, Dict, Callable
from functools import wraps

from config import get_settings


class SimpleCache:
    """简单内存缓存实现"""
    
    def __init__(self, ttl: int = 300):
        """
        初始化缓存
        
        Args:
            ttl: 缓存生存时间（秒）
        """
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._ttl = ttl
    
    def _generate_key(self, func_name: str, args: tuple, kwargs: dict) -> str:
        """生成缓存键"""
        key_data = {
            'func': func_name,
            'args': args,
            'kwargs': kwargs
        }
        key_str = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        if key not in self._cache:
            return None
        
        cache_item = self._cache[key]
        if time.time() - cache_item['timestamp'] > self._ttl:
            del self._cache[key]
            return None
        
        return cache_item['value']
    
    def set(self, key: str, value: Any) -> None:
        """设置缓存值"""
        self._cache[key] = {
            'value': value,
            'timestamp': time.time()
        }
    
    def clear(self) -> None:
        """清空缓存"""
        self._cache.clear()
    
    def size(self) -> int:
        """获取缓存大小"""
        return len(self._cache)


# 全局缓存实例
_cache: SimpleCache = None


def get_cache() -> SimpleCache:
    """获取全局缓存实例"""
    global _cache
    if _cache is None:
        settings = get_settings()
        _cache = SimpleCache(ttl=settings.cache_ttl)
    return _cache


def cached(ttl: int = None):
    """
    缓存装饰器
    
    Args:
        ttl: 缓存生存时间（秒）
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_cache()
            if ttl:
                cache._ttl = ttl
            
            key = cache._generate_key(func.__name__, args, kwargs)
            
            # 尝试从缓存获取
            cached_result = cache.get(key)
            if cached_result is not None:
                return cached_result
            
            # 执行函数并缓存结果
            result = func(*args, **kwargs)
            cache.set(key, result)
            
            return result
        
        return wrapper
    return decorator