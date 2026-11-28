// Engine entry point. The real engine (./engine, BUILD_PLAN 1.3) is the default.
// Plan B (DECISIONS E7): open the app with `?engine=mock` to use the scripted mock (./mock).
// The choice is kept in sessionStorage (key `edurism.engine.v1`, value "mock", no personal
// data), so it survives route changes and reloads in this tab. `?engine=real` clears it.
import { createEngine as createRealEngine } from './engine';
import { createEngine as createMockEngine } from './mock';
import type { CreateEngine } from './types';

export const ENGINE_STORAGE_KEY = 'edurism.engine.v1';

function currentSearch(): string {
  return typeof window === 'undefined' ? '' : window.location.search;
}

/** True when this tab uses the mock engine. `?engine=mock` / `?engine=real` set or clear it. */
export function isMockEngineSelected(search: string = currentSearch()): boolean {
  const param = new URLSearchParams(search).get('engine');
  try {
    if (param === 'mock') window.sessionStorage.setItem(ENGINE_STORAGE_KEY, 'mock');
    else if (param === 'real') window.sessionStorage.removeItem(ENGINE_STORAGE_KEY);
    else return window.sessionStorage.getItem(ENGINE_STORAGE_KEY) === 'mock';
  } catch {
    // Storage blocked: the choice then lasts only while the parameter is in the URL.
  }
  return param === 'mock';
}

export const createEngine: CreateEngine = (content, opts) =>
  isMockEngineSelected() ? createMockEngine(content, opts) : createRealEngine(content, opts);

export type { Ask, AskLang, CreateEngine, Diagnosis, Engine, EngineOptions } from './types';
