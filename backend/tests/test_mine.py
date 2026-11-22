"""Mi base: empieza vacía, crece con cada APK, recalcula frecuencias y galaxia, y nunca se mezcla
con la base de demostración."""
import copy

from fastapi.testclient import TestClient

from backend.main import app, bases

client = TestClient(app)


def fake(i, perms, trackers=(), cat="linternas"):
    return {"id": f"real-{i:03d}", "name": f"App {i}", "package": f"com.x.app{i}", "version": "1",
            "perms": list(perms), "raw_permissions": [], "latent": [],
            "trackers": [{"name": t, "type": "Analítica", "desc": "", "matched_prefix": "x"} for t in trackers],
            "secrets": [], "leaks": [], "config": [], "synthetic": False}


def setup_module():
    for a in list(bases.mine.apps):
        bases.mine.remove(a["id"])


def test_empieza_vacia():
    info = client.get("/api/bases").json()
    assert info["mine"]["size"] == 0 and info["demo"]["size"] > 300
    g = client.get("/api/galaxy?base=mine").json()
    assert g["points"] == [] and g["synthetic"] is False
    assert client.get("/api/demos?base=mine").json() == []


def test_crece_y_recalcula():
    demo_before = copy.deepcopy(bases.demo.stats)
    bases.mine.upsert(fake(1, ["CAMERA"]), "linternas", suggested=True)
    g = client.get("/api/galaxy?base=mine").json()
    assert len(g["points"]) == 1
    assert bases.mine.stats["linternas"]["n"] == 1
    bases.mine.upsert(fake(2, ["CAMERA", "LOC"]), "linternas", suggested=False)
    assert len(client.get("/api/galaxy?base=mine").json()["points"]) == 2
    assert bases.mine.stats["linternas"]["count"]["LOC"] == 1
    assert bases.demo.stats == demo_before                      # la demostración no cambia
    assert "real-001" not in bases.demo.by_id                   # y no se mezclan
    ids = [a["id"] for a in client.get("/api/demos?base=mine").json()]
    assert set(ids) == {"real-001", "real-002"}


def test_pocas_apps_no_hay_excesivos_ni_predicciones():
    R = client.get("/api/app/real-002?base=mine").json()
    assert R["base"]["id"] == "mine" and R["in_mine"] is True
    assert R["insufficient"] == {"n": 2, "min": 10}
    assert R["permissions"]["excessive"] == [] and R["predictions"] == []
    # la misma app comparada contra la demostración sí tiene excesivos (LOC no es típico en linternas)
    D = client.get("/api/app/real-002?base=demo").json()
    assert D["insufficient"] is None and "LOC" in [e["id"] for e in D["permissions"]["excessive"]]


def test_con_suficientes_apps_ya_hay_excesivos():
    for i in range(3, 12):
        bases.mine.upsert(fake(i, ["CAMERA"]), "linternas", suggested=False)
    R = client.get("/api/app/real-002?base=mine").json()
    assert R["insufficient"] is None and R["category_size"] == 11
    assert [e["id"] for e in R["permissions"]["excessive"]] == ["LOC"]     # 1 de 11 apps pide LOC
    assert R["permissions"]["excessive"][0]["category_freq"] == round(1 / 11, 4)


def test_corregir_categoria_se_guarda_y_recalcula():
    R = client.post("/api/app/real-001/category?base=mine", json={"category": "fotos"}).json()
    assert R["category"] == {**R["category"], "id": "fotos", "suggested": False}
    assert bases.mine.by_id["real-001"]["cat"] == "fotos"
    assert bases.mine.stats["fotos"]["n"] == 1 and bases.mine.stats["linternas"]["n"] == 10
    # la categoría corregida también se usa al ver la app contra la demostración
    assert client.get("/api/app/real-001?base=demo").json()["category"]["id"] == "fotos"


def test_quitar_de_mi_base():
    n = len(bases.mine.apps)
    info = client.delete("/api/mine/real-011").json()
    assert info["size"] == n - 1
    assert "real-011" not in bases.mine.by_id
    assert all(p["id"] != "real-011" for p in client.get("/api/galaxy?base=mine").json()["points"])
