import random

from ytmusic_leve.models import Track
from ytmusic_leve.play_queue import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE, PlayQueue


def tr(n):
    return [Track(f"v{i}", f"T{i}") for i in range(n)]


def ids(q):
    return [e.track.video_id for e in q.entries]


def cur(q):
    return q.current.track.video_id if q.current else None


def test_next_prev_and_end():
    q = PlayQueue()
    q.set_tracks(tr(3), 1)
    assert cur(q) == "v1"
    assert q.next().track.video_id == "v2"
    assert q.next() is None  # fim sem repeat
    assert cur(q) == "v2"
    assert q.prev().track.video_id == "v1"
    q.jump(0)
    assert q.prev().track.video_id == "v0"  # no início fica


def test_repeat_all_wraps_both_ways():
    q = PlayQueue()
    q.set_tracks(tr(3), 2)
    q.repeat = REPEAT_ALL
    assert q.next(auto=True).track.video_id == "v0"
    assert q.prev().track.video_id == "v2"


def test_repeat_one_auto_repeats_manual_advances():
    q = PlayQueue()
    q.set_tracks(tr(3), 0)
    q.repeat = REPEAT_ONE
    assert q.next(auto=True).track.video_id == "v0"
    assert q.next(auto=False).track.video_id == "v1"
    q.jump(2)
    assert q.next(auto=False).track.video_id == "v0"  # manual no fim dá a volta


def test_cycle_repeat():
    q = PlayQueue()
    assert [q.cycle_repeat() for _ in range(3)] == [REPEAT_ALL, REPEAT_ONE, REPEAT_OFF]


def test_shuffle_keeps_current_first_and_restores_order():
    q = PlayQueue(random.Random(1))
    q.set_tracks(tr(10), 4)
    q.set_shuffle(True)
    assert cur(q) == "v4" and q.index == 0
    assert sorted(ids(q)) == sorted(f"v{i}" for i in range(10))
    q.next(); q.next()
    playing = cur(q)
    q.set_shuffle(False)
    assert ids(q) == [f"v{i}" for i in range(10)]
    assert cur(q) == playing


def test_items_added_during_shuffle_survive_unshuffle():
    q = PlayQueue(random.Random(2))
    q.set_tracks(tr(4), 0)
    q.set_shuffle(True)
    q.add([Track("x", "X")])
    q.play_next([Track("y", "Y")])
    assert ids(q)[1] == "y"
    q.set_shuffle(False)
    assert "x" in ids(q) and "y" in ids(q)
    assert ids(q).index("y") == 1  # depois da atual (v0) na ordem original
    assert ids(q)[2] == "x"  # bloco "Adicionadas por você" logo depois da atual, antes do contexto


def test_remove_before_current_and_current():
    q = PlayQueue()
    q.set_tracks(tr(4), 2)
    assert q.remove(0) is False
    assert cur(q) == "v2" and q.index == 1
    assert q.remove(1) is True
    assert cur(q) == "v3"
    assert q.remove(1) is True  # remove a última que é a atual
    assert cur(q) == "v1"
    q.remove(0); q.remove(0)
    assert q.current is None and q.index == -1
    assert q.remove(5) is False


def test_move_keeps_current():
    q = PlayQueue()
    q.set_tracks(tr(5), 2)
    q.move(2, 0)
    assert ids(q) == ["v2", "v0", "v1", "v3", "v4"] and q.index == 0
    q.move(4, 1)
    assert ids(q) == ["v2", "v4", "v0", "v1", "v3"] and cur(q) == "v2"
    q.move(9, 0)  # inválido: ignora
    assert len(q) == 5


def test_play_next_and_add_on_empty():
    q = PlayQueue()
    q.play_next([Track("a", "A")])
    assert cur(q) == "a"
    q.add([Track("b", "B")])
    q.play_next([Track("c", "C")])
    assert ids(q) == ["a", "c", "b"]


def test_extend_unique_skips_duplicates():
    q = PlayQueue()
    q.set_tracks(tr(2))
    new = q.extend_unique([Track("v1", "dup"), Track("n", "N"), Track("n", "N2")])
    assert [e.track.video_id for e in new] == ["n"]
    assert ids(q) == ["v0", "v1", "n"]


def test_duplicates_are_distinct_entries():
    q = PlayQueue()
    q.set_tracks([Track("a", "A"), Track("a", "A")], 1)
    assert q.remove(0) is False
    assert q.index == 0 and cur(q) == "a"


def test_upcoming():
    q = PlayQueue()
    q.set_tracks(tr(4), 2)
    assert [e.track.video_id for e in q.upcoming(2)] == ["v3"]
    q.repeat = REPEAT_ALL
    assert [e.track.video_id for e in q.upcoming(2)] == ["v3", "v0"]
    q2 = PlayQueue()
    q2.set_tracks(tr(1))
    q2.repeat = REPEAT_ALL
    assert q2.upcoming(2) == []



def users(q):
    return [e.track.video_id for e in q.entries if e.user]


def test_user_adds_go_before_context_in_order():
    q = PlayQueue()
    q.set_tracks(tr(4), 0)
    q.add([Track("a", "A")])
    q.add([Track("b", "B")])
    assert ids(q) == ["v0", "a", "b", "v1", "v2", "v3"] and users(q) == ["a", "b"]
    q.extend_unique([Track("r", "R")])  # autoplay: fim da fila, não é do usuário
    assert ids(q)[-1] == "r" and "r" not in users(q)


def test_add_without_context_appends():
    q = PlayQueue()
    q.set_tracks(tr(2), 1)
    q.add([Track("a", "A")])
    assert ids(q) == ["v0", "v1", "a"]


def test_shuffle_keeps_user_block_after_current_and_demotes_old_users():
    q = PlayQueue(random.Random(3))
    q.set_tracks(tr(8), 0)
    q.add([Track("old", "O")])          # vira histórico depois
    q.next()                            # agora toca "old"
    q.next()                            # agora v1; "old" ficou para trás
    q.add([Track("u1", "U1")]); q.add([Track("u2", "U2")])
    q.set_shuffle(True)
    assert ids(q)[:3] == ["v1", "u1", "u2"]
    assert users(q) == ["u1", "u2"]     # "old" virou contexto


def test_move_sets_flag_by_destination():
    q = PlayQueue()
    q.set_tracks(tr(6), 0)
    q.add([Track("u", "U")])            # [v0, u, v1..v5]
    q.move(4, 1)                        # v3 para logo após a atual -> do usuário
    assert q.entries[1].track.video_id == "v3" and q.entries[1].user
    q.move(1, 5)                        # de volta para o meio do contexto -> não é
    assert not q.entries[5].user


def test_prev_and_jump_back_add_creates_block_after_new_current():
    q = PlayQueue()
    q.set_tracks(tr(5), 1)
    q.add([Track("u1", "U1")])          # [v0, v1*, u1, v2, v3, v4]
    q.prev()                            # atual v0; após ela vem v1 (contexto)
    q.add([Track("a", "A")])
    assert ids(q)[:3] == ["v0", "a", "v1"] and users(q) == ["a", "u1"]
    q.jump(0)
    q.add([Track("b", "B")])
    assert ids(q)[:4] == ["v0", "a", "b", "v1"]
