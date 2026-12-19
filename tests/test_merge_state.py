import json, subprocess, sys, tempfile, os
ROOT = os.path.join(os.path.dirname(__file__), "..")
def merge(a, b):
    with tempfile.TemporaryDirectory() as d:
        pa, pb, po = [os.path.join(d, n) for n in ("a.json","b.json","o.json")]
        json.dump(a, open(pa,"w")); json.dump(b, open(pb,"w"))
        subprocess.run([sys.executable, os.path.join(ROOT,"scripts/merge_state.py"), pa, pb, po], check=True)
        return json.load(open(po))
def test_history_union():
    m = merge({"used_links":["a","b"],"used_titles":["t1"]},
              {"used_links":["b","c"],"used_titles":["t2"]})
    assert m["used_links"] == ["a","b","c"] and m["used_titles"] == ["t1","t2"]
def test_publish_state_union_theirs_wins():
    m = merge({"published":{"k1":{"permalink":"old"},"k2":{}}},
              {"published":{"k1":{"permalink":"new"},"k3":{}}})
    assert set(m["published"]) == {"k1","k2","k3"}
    assert m["published"]["k1"]["permalink"] == "new"
def test_audio_history_union():
    m = merge({"used":["x"],"counts":{"a":1}}, {"used":["x","y"],"counts":{"b":2}})
    assert m["used"] == ["x","y"] and m["counts"] == {"a":1,"b":2}
