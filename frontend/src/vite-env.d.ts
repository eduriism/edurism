/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend base URL, e.g. https://api.example.org. Empty or unset: translation is off. */
  readonly VITE_API_BASE_URL?: string;
  /** '1' turns on POST /intake (free-text problem). TODO(backend): drop once it's deployed. */
  readonly VITE_INTAKE_ENABLED?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
