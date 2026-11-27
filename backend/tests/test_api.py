import io
import zipfile

from fastapi.testclient import TestClient

from backend.main import app, bases

client = TestClient(app)
demo = bases.demo


def test_galaxia_devuelve_puntos():
    r = client.get("/api/galaxy")
    assert r.status_code == 200
    doc = r.json()
    assert doc["base"]["id"] == "demo" and doc["synthetic"] is True
    assert len(doc["points"]) > 300
    p = doc["points"][0]
    assert {"id", "name", "cat", "x", "y", "perms_count", "trackers_count"} <= set(p)
    assert all(-1.0001 <= q["x"] <= 1.0001 and -1.0001 <= q["y"] <= 1.0001 for q in doc["points"])


def test_categorias_y_conocimiento():
    assert len(client.get("/api/categories").json()) == 11
    kb = client.get("/api/knowledge").json()
    assert len(kb["nodes"]) == 17 + 17 + 12 + 5   # permisos, datos, inferencias, riesgos


def test_informe_de_una_app_del_dataset():
    ex = client.get("/api/demos").json()
    assert len(ex) == 4
    R = client.get(f"/api/app/{ex[0]['id']}").json()
    for k in ("id", "name", "category", "score", "permissions", "trackers", "secrets", "leaks", "config", "graph",
              "predictions", "neighbors", "base", "insufficient"):
        assert k in R
    assert R["insufficient"] is None and R["base"]["id"] == "demo"
    assert len(R["neighbors"]) == 8
    assert 0 <= R["score"]["value"] <= 100
    ids = {n["id"] for n in R["graph"]["nodes"]}
    assert all((a == "APP" or a in ids) and b in ids for a, b in R["graph"]["edges"])
    exc = {e["id"] for e in R["permissions"]["excessive"]}
    assert exc == set(R["permissions"]["all"]) - set(R["permissions"]["typical"])   # P \ T


def test_cambiar_categoria_de_app_demo_no_la_guarda():
    a = demo.apps[0]
    other = "prestamos" if a["cat"] != "prestamos" else "linternas"
    R = client.post(f"/api/app/{a['id']}/category", json={"category": other}).json()
    assert R["category"]["id"] == other
    assert demo.by_id[a["id"]]["cat"] == a["cat"]
    assert client.post(f"/api/app/{a['id']}/category", json={"category": "nada"}).status_code == 400


def test_comparar():
    a, b = demo.apps[0]["id"], demo.apps[1]["id"]
    C = client.get(f"/api/compare?a={a}&b={b}").json()
    assert 0 <= C["similarity"] <= 1
    Pa, Pb = set(demo.apps[0]["perms"]), set(demo.apps[1]["perms"])
    assert set(C["shared"]) == Pa & Pb and set(C["only_a"]) == Pa - Pb and set(C["only_b"]) == Pb - Pa


def test_errores_de_subida():
    r = client.post("/api/analyze", files={"file": ("notas.txt", b"hola", "text/plain")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_apk"
    r = client.post("/api/analyze", files={"file": ("falso.apk", b"no soy un zip", "application/octet-stream")})
    assert r.json()["error"]["code"] == "invalid_apk"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("hola.txt", "sin manifest")
    r = client.post("/api/analyze", files={"file": ("zip.apk", buf.getvalue(), "application/octet-stream")})
    assert r.json()["error"]["code"] == "invalid_apk"
    assert len(bases.mine.apps) == 0 or all(a["id"] for a in bases.mine.apps)   # los fallos no entran a Mi base


def test_app_inexistente():
    assert client.get("/api/app/no-existe").status_code == 404
    assert client.delete("/api/mine/no-existe").status_code == 404
    assert client.get("/api/galaxy?base=otra").status_code == 422


def test_limite_de_tamano_sale_de_la_configuracion(monkeypatch):
    from backend.analysis import knowledge
    info = client.get("/api/bases").json()
    assert info["max_upload_mb"] == 1024 and info["max_upload_text"] == "1 GB"
    # con un límite pequeño, un archivo que lo supera se rechaza con 413 sin analizarse
    cfg = dict(knowledge.config()); cfg["max_upload_mb"] = 1
    monkeypatch.setattr(knowledge, "config", lambda: cfg)
    r = client.post("/api/analyze", files={"file": ("grande.apk", b"0" * (1024 * 1024 + 10))}, data={"job_id": "big"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "too_large"
