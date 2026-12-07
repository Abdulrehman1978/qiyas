"""qiyas: a metrics engine that cannot double count."""
__version__ = "0.1.0"
from .compiler import FanOut, Query, compile_query, naive_sql  # noqa: E402
from .model import Model, ModelError  # noqa: E402
__all__ = ["Model", "ModelError", "Query", "compile_query", "naive_sql", "FanOut", "__version__"]
