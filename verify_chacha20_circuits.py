#!/usr/bin/env python3
"""Zero-dependency independent verifier for VerifyHash ChaCha20 Boolean circuits (RFC 8439)."""
import json, os, random, struct

CHACHA_CONST = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]

def chacha20_block(init_words):
    def r32(v, k): return ((v << k) | (v >> (32 - k))) & 0xFFFFFFFF
    x = list(init_words)
    def q(a, b, c, d):
        x[a] = (x[a] + x[b]) & 0xFFFFFFFF; x[d] = r32(x[d] ^ x[a], 16)
        x[c] = (x[c] + x[d]) & 0xFFFFFFFF; x[b] = r32(x[b] ^ x[c], 12)
        x[a] = (x[a] + x[b]) & 0xFFFFFFFF; x[d] = r32(x[d] ^ x[a], 8)
        x[c] = (x[c] + x[d]) & 0xFFFFFFFF; x[b] = r32(x[b] ^ x[c], 7)
    for _ in range(10):
        q(0, 4, 8, 12); q(1, 5, 9, 13); q(2, 6, 10, 14); q(3, 7, 11, 15)
        q(0, 5, 10, 15); q(1, 6, 11, 12); q(2, 7, 8, 13); q(3, 4, 9, 14)
    return [(x[i] + init_words[i]) & 0xFFFFFFFF for i in range(16)]

def parse_slp(path):
    gates = []
    in_slp = False
    with open(path) as f:
        for line in f:
            s = line.strip()
            if s == "begin SLP": in_slp = True; continue
            if s == "end SLP": break
            if not in_slp or not s or s.startswith("#"): continue
            op, out, a, b = s.split()
            assert op in ("AND", "XOR", "XNOR"), f"Forbidden op {op}"
            gates.append((op, out, a, b))
    return gates

def check_circuit(entry, root, nvec=128):
    path = os.path.join(root, entry["file"])
    gates = parse_slp(path)
    fc = entry["fixed_const"]
    in_names = ([f"k{i+1}" for i in range(256)] + [f"c{i+1}" for i in range(32)] + [f"n{i+1}" for i in range(96)]
                if fc else [f"x{i+1}" for i in range(512)])
    out_names = [f"y{i+1}" for i in range(512)]

    gd = {nm: 0 for nm in in_names}
    ad = {nm: 0 for nm in in_names}
    cnt = {"AND": 0, "XOR": 0, "XNOR": 0}
    producers = {}
    for op, out, a, b in gates:
        assert a in gd and b in gd, f"Undefined wire {a}/{b}"
        assert out not in gd, f"Redefined wire {out}"
        cnt[op] += 1
        gd[out] = max(gd[a], gd[b]) + 1
        ad[out] = max(ad[a], ad[b]) + (1 if op == "AND" else 0)
        producers[out] = (a, b)
    live = set(out_names)
    stack = list(out_names)
    while stack:
        w = stack.pop()
        if w in producers:
            a, b = producers[w]
            if a not in live: live.add(a); stack.append(a)
            if b not in live: live.add(b); stack.append(b)
    dead = sum(1 for _, out, _, _ in gates if out not in live)
    max_gd = max(gd[w] for w in out_names)
    max_ad = max(ad[w] for w in out_names)
    assert len(gates) == entry["total_gates"] and cnt["AND"] == entry["and"] and cnt["XOR"] == entry["xor"] and cnt["XNOR"] == entry["xnor"]
    assert max_gd == entry["gate_depth"] and max_ad == entry["and_depth"] and dead == 0

    # RFC 8439 Section 2.3.2 official test vector
    rfc_init = (list(CHACHA_CONST)
                + list(struct.unpack("<8I", bytes(range(32))))
                + [1]
                + list(struct.unpack("<3I", bytes.fromhex("000000090000004a00000000"))))
    rfc_exp = [
        0xe4e7f110, 0x15593bd1, 0x1fdd0f50, 0xc47120a3,
        0xc7f4d1c7, 0x0368c033, 0x9aaa2204, 0x4e6cd4c3,
        0x466482d2, 0x09aa9f07, 0x05d7c214, 0xa2028bd9,
        0xd19c12b5, 0xb94e16de, 0xe883d0cb, 0x4e3c50a2,
    ]
    assert chacha20_block(rfc_init) == rfc_exp

    rng = random.Random(20261211)
    states = [rfc_init if k == 0 else ((list(CHACHA_CONST) + [rng.getrandbits(32) for _ in range(12)]) if fc else [rng.getrandbits(32) for _ in range(16)]) for k in range(nvec)]
    exps = [chacha20_block(s) for s in states]

    def eval_circuit(glist, mutate_last=False):
        env = {nm: 0 for nm in in_names}
        for k in range(nvec):
            bit = 1 << k
            words = states[k][4:] if fc else states[k]
            for w, val in enumerate(words):
                for b in range(32):
                    if (val >> b) & 1: env[in_names[w*32+b]] |= bit
        mask = (1 << nvec) - 1
        last = len(glist) - 1
        for idx, (op, out, a, b) in enumerate(glist):
            if mutate_last and idx == last:
                op = "XNOR" if op == "XOR" else "XOR"
            va, vb = env[a], env[b]
            if op == "AND": env[out] = va & vb
            elif op == "XOR": env[out] = va ^ vb
            else: env[out] = (va ^ vb) ^ mask
        for w in range(16):
            for b in range(32):
                exp = 0
                for k in range(nvec):
                    if (exps[k][w] >> b) & 1: exp |= (1 << k)
                if env[f"y{w*32+b+1}"] != exp:
                    return False
        return True

    assert eval_circuit(gates, False), f"Functional mismatch in {entry['name']}"
    assert not eval_circuit(gates, True), f"Mutation control did not fail in {entry['name']}"
    print(f"  [PASS] {entry['name']:32s} | {len(gates):7d}g | {cnt['AND']:6d}A | GD={max_gd:4d} | AD={max_ad:4d} | 0 NOT | 0 dead | 128/128 + mutation OK")

def main():
    root = os.path.dirname(os.path.abspath(__file__))
    idx = json.load(open(os.path.join(root, "circuits/index.json")))
    for e in idx:
        check_circuit(e, root)
    print(f"ALL {len(idx)} CHACHA20 CIRCUITS VERIFIED.")

if __name__ == "__main__":
    main()
