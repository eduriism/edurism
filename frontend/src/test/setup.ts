import '@testing-library/jest-dom/vitest';
import { cleanup, configure } from '@testing-library/react';
import { afterEach } from 'vitest';

// findBy*/waitFor default to 1 s; the lazy page chunks plus content load can take longer when
// the machine is busy (seen as flaky App/screens tests on Windows). Real failures still fail.
configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  cleanup();
});
