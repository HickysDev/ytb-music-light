import threading
import time

from ytmusic_leve.stream import Resolver, StreamInfo


def make_factory(delay=0.0, fail=(), log=None, gate=None):
    def factory(cache_name):
        def extract(vid):
            if log is not None:
                log.append((cache_name, vid))
            if gate is not None:
                gate.wait(5)
            time.sleep(delay)
            if vid in fail:
                raise RuntimeError("ERROR: Video unavailable")
            return StreamInfo(vid, f"http://s/{vid}", time.time() + 3600)
        return extract
    return factory


def collect(r):
    got = []
    r.resolved.connect(lambda vid, info, err, origin: got.append((vid, bool(info), err, origin)))
    return got


def test_request_then_cache(qtbot):
    r = Resolver(make_factory())
    got = collect(r)
    r.request("a")
    qtbot.waitUntil(lambda: len(got) == 1, timeout=3000)
    assert got[0][:2] == ("a", True) and got[0][3] == "user"
    r.request("a")
    assert got[-1] == ("a", True, "", "cache")
    r.shutdown()


def test_failure_message(qtbot):
    r = Resolver(make_factory(fail={"x"}))
    got = collect(r)
    r.request("x")
    qtbot.waitUntil(lambda: bool(got), timeout=3000)
    assert got[0][1] is False and "indisponível" in got[0][2]
    r.shutdown()


def test_superseded_user_request_is_dropped_and_can_be_requested_again(qtbot):
    gate = threading.Event()
    log = []
    r = Resolver(make_factory(log=log, gate=gate))
    got = collect(r)
    r.request("a")          # ocupa o worker
    time.sleep(0.1)
    r.request("b")          # fica na fila…
    r.request("c")          # …e é substituído por c
    gate.set()
    qtbot.waitUntil(lambda: any(g[0] == "c" for g in got), timeout=3000)
    assert not any(v == "b" for _, v in log)
    r.request("b")          # não pode ter ficado "preso" como em andamento
    qtbot.waitUntil(lambda: any(g[0] == "b" for g in got), timeout=3000)
    r.shutdown()


def test_user_not_blocked_by_preload(qtbot):
    gate = threading.Event()
    log = []

    def factory(cache_name):
        def extract(vid):
            log.append((cache_name, vid))
            if cache_name.endswith("preload"):
                gate.wait(5)
            return StreamInfo(vid, "u", time.time() + 3600)
        return extract

    r = Resolver(factory)
    got = collect(r)
    r.preload(["p1", "p2"])
    time.sleep(0.1)
    t0 = time.time()
    r.request("u1")
    qtbot.waitUntil(lambda: any(g[0] == "u1" for g in got), timeout=2000)
    assert time.time() - t0 < 1.0
    gate.set()
    qtbot.waitUntil(lambda: any(g[0] == "p2" for g in got), timeout=3000)
    r.request("p2")
    assert got[-1][3] == "cache"  # preload abastece o cache para a troca instantânea
    r.shutdown()


def test_request_while_preloading_same_id_gets_single_result(qtbot):
    gate = threading.Event()
    log = []
    r = Resolver(make_factory(log=log, gate=gate))
    got = collect(r)
    r.preload(["z"])
    time.sleep(0.1)
    r.request("z")
    gate.set()
    qtbot.waitUntil(lambda: bool(got), timeout=3000)
    qtbot.wait(300)
    assert [g[0] for g in got] == ["z"] and len(log) == 1
    r.shutdown()
