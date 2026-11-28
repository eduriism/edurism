import { describe, expect, it } from 'vitest';
import { nextAfterResult } from './flow';

describe('nextAfterResult', () => {
  it('maps each outcome to its next screen, and unknown to none', () => {
    expect(nextAfterResult('concept')).toBe('/repair');
    expect(nextAfterResult('language')).toBe('/words');
    expect(nextAfterResult('none')).toBe('/retry');
    expect(nextAfterResult('unknown')).toBeNull();
  });
});
