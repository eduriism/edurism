/**
 * Tiny exact rational type. Always reduced, denominator always positive,
 * so two equal values have identical fields.
 */
export interface Fraction {
  readonly num: bigint;
  readonly den: bigint;
}

const ZERO = BigInt(0);
const ONE = BigInt(1);

function abs(n: bigint): bigint {
  return n < ZERO ? -n : n;
}

function gcd(a: bigint, b: bigint): bigint {
  let x = abs(a);
  let y = abs(b);
  while (y !== ZERO) {
    [x, y] = [y, x % y];
  }
  return x;
}

/** Build a reduced fraction. Returns `null` when `den` is zero. */
export function fraction(num: bigint, den: bigint = ONE): Fraction | null {
  if (den === ZERO) return null;
  const sign = den < ZERO ? -ONE : ONE;
  const g = gcd(num, den);
  // g is never 0 here because den !== 0.
  return { num: (sign * num) / g, den: (sign * den) / g };
}

export function fractionEquals(a: Fraction, b: Fraction): boolean {
  return a.num === b.num && a.den === b.den;
}

/** `"1/2"`, `"-3"` … for display and debugging. */
export function fractionToString(f: Fraction): string {
  return f.den === ONE ? f.num.toString() : `${f.num.toString()}/${f.den.toString()}`;
}
