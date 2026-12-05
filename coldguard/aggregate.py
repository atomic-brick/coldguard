"""Fleet aggregator (SCOPE U4): many site stores -> one fleet store.

Relate has no Relate-to-Relate sync (pull/push talk to Neo4j/Aura), so this is a plain Python merge job.
Each source store (one per site or per gateway) is opened read-only. Its decision records (Change,
Evaluation, Approval, Incident, Update) are copied into the destination under a namespaced id
(`<source>/<id>`), and their relationships to shared fleet nodes (Unit, Person, Batch, ...) are re-attached
by stable key. Running it twice gives the same result (MERGE, not CREATE).

Each site's records travel as one message: `{"protocol": "coldguard-sync/1", source, rev, payload, sha256}`.
The receiver refuses a message whose protocol major version it doesn't speak or whose hash doesn't match its
content, so a newer gateway can't silently feed an older aggregator and a corrupted or edited message never
merges (versioned, checked messages between devices: E. White, Making Embedded Systems, 2nd ed.).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from coldguard import graphio

AUDIT_LABELS = ["Change", "Evaluation", "Approval", "Incident", "Update"]   # checkpoints stay with their chain
SHARED_KEYS = {"Product": "name", "Category": "name", "Role": "name", "ControllerModel": "name", "Vendor": "name",
               "Operation": "name", "State": "name"}


def _key(labels: list[str]) -> str:
    return next((SHARED_KEYS[l] for l in labels if l in SHARED_KEYS), "id")


PROTOCOL = "coldguard-sync/1"


class SyncRejected(ValueError):
    pass


def _digest(protocol, source, rev, payload) -> str:
    canon = json.dumps({"protocol": protocol, "source": source, "rev": rev, "payload": payload},
                       sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()


def export_message(name: str, path: Path) -> dict:
    """Read one source store (read-only) and package its decision records as a sync message."""
    src = graphio.connect(path, read_only=True)
    try:
        nodes = src.execute("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $audit) "
                            "RETURN labels(n) AS labels, properties(n) AS props", {"audit": AUDIT_LABELS}).fetchall()
        rels = src.execute("""
            MATCH (a)-[r]->(b)
            WHERE any(l IN labels(a) WHERE l IN $audit) OR any(l IN labels(b) WHERE l IN $audit)
            RETURN labels(a) AS la, properties(a) AS pa, type(r) AS type, properties(r) AS pr,
                   labels(b) AS lb, properties(b) AS pb
            """, {"audit": AUDIT_LABELS}).fetchall()
    finally:
        src.close()
    payload = {"nodes": [dict(n) for n in nodes], "rels": [dict(r) for r in rels]}
    rev = len(payload["nodes"])
    return {"protocol": PROTOCOL, "source": name, "rev": rev, "payload": payload,
            "sha256": _digest(PROTOCOL, name, rev, payload)}


def verify_message(msg: dict) -> None:
    proto = str(msg.get("protocol", ""))
    family, _, ver = proto.partition("/")
    major = ver.split(".")[0]
    if family != "coldguard-sync" or major != PROTOCOL.split("/")[1]:
        raise SyncRejected(f"unsupported protocol {proto!r}; this aggregator speaks {PROTOCOL}")
    if _digest(proto, msg.get("source"), msg.get("rev"), msg.get("payload")) != msg.get("sha256"):
        raise SyncRejected(f"message from {msg.get('source')!r} fails its hash check; not merged")


def merge_message(msg: dict, dest_conn) -> dict:
    """Verify, then merge one message into the fleet store in one transaction."""
    verify_message(msg)
    name, nodes, rels = msg["source"], msg["payload"]["nodes"], msg["payload"]["rels"]
    copied = {"nodes": 0, "relationships": 0}

    def ref(labels, props):
        label = next((l for l in labels if l in AUDIT_LABELS), labels[0])
        if label in AUDIT_LABELS:
            return label, "_src_key", f"{name}/{props.get('id')}"
        k = _key(labels)
        return label, k, props.get(k)

    dest_conn.autocommit = False
    try:
        for n in nodes:
            label, k, v = ref(n["labels"], n["props"])
            props = {**n["props"], "id": v, "source": name}     # ids are only unique within one store
            dest_conn.execute(f"MERGE (x:{label} {{_src_key: {graphio.lit(v)}}}) SET x += {graphio._props(props)}")
            copied["nodes"] += 1
        for r in rels:
            la, ka, va = ref(r["la"], r["pa"])
            lb, kb, vb = ref(r["lb"], r["pb"])
            dest_conn.execute(
                f"MATCH (a:{la} {{{ka}: {graphio.lit(va)}}}), (b:{lb} {{{kb}: {graphio.lit(vb)}}}) "
                f"MERGE (a)-[x:{r['type']}]->(b) SET x += {graphio._props(r['pr'] or {})}")
            copied["relationships"] += 1
        dest_conn.commit()
    except BaseException:
        dest_conn.rollback()
        raise
    finally:
        dest_conn.autocommit = True
    return copied


def aggregate(sources: dict[str, Path], dest_conn) -> dict:
    """sources: {name: store path}. dest_conn: a writable connection holding the shared fleet graph."""
    copied = {"nodes": 0, "relationships": 0}
    for name, path in sources.items():
        c = merge_message(export_message(name, path), dest_conn)
        copied = {k: copied[k] + c[k] for k in copied}
    return copied
