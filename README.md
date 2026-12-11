# ChaCha20 Boolean Circuits: 61,444 Gates (10,400 ANDs) and AND-Depth 465

Verified straight-line Boolean circuits strictly over the 2-input gate basis `{AND, XOR, XNOR}` (**zero `NOT` gates, zero dead gates**) implementing the **IETF RFC 8439 ChaCha20 20-round block function** (512-bit keystream output per block), for both standard RFC 8439 inputs (`ChaCha20-Block384`: 256-bit key + 32-bit counter + 96-bit nonce with the 128-bit constant `"expand 32-byte k"` folded) and general 16-word state (`ChaCha20-State512`: strictly `{AND, XOR}`, zero `XNOR`, zero `NOT`).

## Headline Results & Pareto Frontier

| Circuit | Inputs | Total Gates | AND | XOR | XNOR | NOT | Gate Depth | AND-Depth | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Textbook ripple baseline (general state)** | 512 | — | **10,416** | — | — | — | — | — | Exact `336 × 31` ANDs for 320 round + 16 feedforward 32-bit additions |
| **`chacha20_block384_min_gate`** *(this release)* | 384 | **61,444** | **10,400** | 50,987 | 57 | **0** | **5,326** | **1,730** | Smallest gate & AND count in this release (-16 ANDs via constant folding of `"expand 32-byte k"`) |
| **`chacha20_block384_balanced_bk`** *(this release)* | 384 | **83,521** | **34,919** | 48,483 | 119 | **0** | **1,358** | **648** | Brent-Kung prefix adders + Round-0 polarity normalization (3.92x lower GD, 2.67x lower AD vs min_gate) |
| **`chacha20_block384_min_ad`** *(this release)* | 384 | **106,669** | **50,347** | 56,203 | 119 | **0** | **1,051** | **465** | Lowest depth in this release (`AD=465` = `5.74 AD/add`, 3.72x lower AD vs min_gate) |
| **`chacha20_state512_min_gate`** *(this release)* | 512 | **61,984** | **10,416** | 51,568 | **0** | **0** | **5,352** | **1,731** | Pure `{AND, XOR}` general 512-bit state (matches exact `336 × 31` ANDs, 0 XNOR, 0 NOT) |
| **`chacha20_state512_balanced_bk`** *(this release)* | 512 | **84,160** | **35,280** | 48,880 | **0** | **0** | **1,358** | **649** | Pure `{AND, XOR}` Brent-Kung general state (0 XNOR, 0 NOT) |
| **`chacha20_state512_min_ad`** *(this release)* | 512 | **107,344** | **50,736** | 56,608 | **0** | **0** | **1,052** | **466** | Pure `{AND, XOR}` Sklansky general state (0 XNOR, 0 NOT) |

Neither the University of Bristol MPC-Circuits archive nor the NIST Circuit Complexity Project (`usnistgov/Circuits`) publishes a ChaCha20 `.slp` benchmark circuit; comparisons are stated against the exact `336 × 31 = 10,416`-AND ripple decomposition and across the Pareto trade-offs inside this release. All six circuits pass 128-vector bitsliced verification including the official **RFC 8439 Section 2.3.2** test vector, with zero dead gates, zero `NOT` gates, and must-fail mutation controls. No claim of proven global lower-bound optimality is made.

## Architectural Summary

1. **Exact `(n-1)`-AND Modular Adders & Pure `{AND, XOR}` General State:** Every 32-bit modular addition uses `31` ANDs (`336 × 31 = 10,416` ANDs total for `ChaCha20-State512`, strictly over `{AND, XOR}` with `0 XNOR` and `0 NOT`). For `ChaCha20-Block384`, folding the 4 constant words `"expand 32-byte k"` (`0x61707865, 0x3320646e, 0x79622d32, 0x6b206574`) into Round 0 and the final feedforward saves `16` ANDs (`10,400` ANDs total).
2. **Round-0 Polarity Normalization:** Materializing one constant-`1` wire (`XNOR(k1, k1)`) normalizes negative polarities immediately after Round 0's constant additions, eliminating `~14,500` downstream polarity-expansion gates inside Brent-Kung and Sklansky prefix trees while remaining 100% inverter-free (`0 NOT`).
3. **Sub-6-AD/Addition Sklansky Overlap:** Because ChaCha20's quarter-round bit-rotations (`ROTL 16, 12, 8, 7`) feed lower-depth LSB bits into higher bit positions of subsequent additions, Sklansky prefix adders overlap carries across consecutive quarter-rounds to reach `AD = 465` across 81 sequential additions (`5.74 AD/add`, `GD = 1,051`).

## References

- **Y. Nir & A. Langley** (2018), *ChaCha20 and Poly1305 for IETF Protocols*, IETF RFC 8439.
- **D. J. Bernstein** (2008), *ChaCha, a variant of Salsa20*.
- **J. Boyar & R. Peralta** (ePrint 2005/402); **J. Sklansky** (1960); **R. P. Brent & H. T. Kung** (1982).

## Reproducibility & Verification

```bash
sha256sum -c SHA256SUMS
python3 verify_chacha20_circuits.py
```

## License

MIT License. See `LICENSE`.
