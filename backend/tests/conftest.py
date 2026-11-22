"""Las pruebas usan una "Mi base" y una caché temporales: nunca tocan las de verdad."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="qsta_test_")
os.environ["QSTA_MINE_DIR"] = os.path.join(_tmp, "mine")
os.environ["QSTA_CACHE_DIR"] = os.path.join(_tmp, "cache")
