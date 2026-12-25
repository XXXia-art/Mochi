import os

"""Exercise the private trial backend on a dedicated temporary port."""

import http.client
import json


def call(path, data=None, **headers):
    c = http.client.HTTPConnection(
        "127.0.0.1", int(os.getenv("MOCHI_TRIAL_PORT", "3000")), timeout=45
    )
    try:
        c.request(
            "POST" if data is not None else "GET", path, body=data, headers=headers
        )
        r = c.getresponse()
        out = r.read()
        assert r.getheader("access-control-allow-origin") is None
        assert "microphone=()" in r.getheader("permissions-policy")
        assert "wasm-unsafe-eval" in r.getheader("content-security-policy")
        return r.status, out
    finally:
        c.close()


def main():
    config = json.loads(call("/config")[1])
    assert len(config["phrases"]) == 16
    headers = {"X-Mochi": config["token"], "Content-Type": "application/octet-stream"}
    sample = call("/sample.gray")[1]
    n = len(sample) // 9216
    assert n in range(6, 177) and n * 9216 == len(sample)
    print("sample", n)
    for u in [
        "/server.py",
        "/../models/cn25.pth",
        "/.git/",
        "/trial/",
        "/config/",
        "/%2e%2e/",
    ]:
        assert call(u)[0] == 404
    for u in ["/vision.js", "/vision.wasm", "/face.task", "/notice"]:
        code, body = call(u)
        assert code == 200 and len(body) > 1000
        print(u, len(body))
    for u in ["/", "/app.js", "/style.css"]:
        print(u, call(u)[0])
    for status, body, options in [
        (403, sample, {}),
        (403, sample, {**headers, "Sec-Fetch-Site": "cross-site"}),
        (415, sample, {"X-Mochi": config["token"]}),
        (413, bytes(9216 * 177), headers),
        (400, bytes(9216 * 5), headers),
        (400, sample[:-2], headers),
        (422, sample[:9216] * 12, headers),
        (422, bytes(9216 * 6), headers),
    ]:
        code, result = call("/api/free", body, **options)
        assert code == status and "error" in json.loads(result), (status, code)
    for mode in ("free", "known"):
        status, raw = call("/api/" + mode, sample, **headers)
        d = json.loads(raw)
        assert status == 200 and d["frames"] == n and "text" in d and "supported" in d
        assert isinstance(d["candidates"], list)
        print(mode, d["state"], len(d["text"]), len(d["candidates"]))
    print("PASSED")


if __name__ == "__main__":
    main()
