from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

spec = spec_from_file_location("sample_workload", Path(__file__).resolve().parents[1] / "server.py")
workload = module_from_spec(spec)
spec.loader.exec_module(workload)


def test_deterministic_keyword_retrieval():
    assert workload.search("synthetic data")[0]["title"] == "Synthetic data in demos"
    assert workload.search("unmatchedquery") == []


def test_http_endpoints():
    with workload.ThreadingHTTPServer(("127.0.0.1", 0), workload.Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            root = f"http://127.0.0.1:{server.server_port}"
            for path in ("/", "/healthz", "/readyz", "/search?q=access"):
                with urlopen(root + path, timeout=3) as response:
                    assert response.status == 200
                    assert response.headers["Content-Type"].startswith("application/json")
            with pytest.raises(HTTPError, match="404"):
                urlopen(root + "/missing", timeout=3)
        finally:
            server.shutdown()
            thread.join()
