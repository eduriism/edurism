// mulberry32 PRNG: docs/BUILD_PLAN.md section 1.3. Must stay bit-identical to the Python
// version in backend/engine (parity test). Returns floats in [0, 1).

/** Seeded RNG. `mulberry32(seed)` is the engine RNG; the simulated learner uses `seed + LEARNER_SEED_OFFSET`. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Offset added to the seed for the simulated learner's RNG (section 1.3). */
export const LEARNER_SEED_OFFSET = 1000003;
