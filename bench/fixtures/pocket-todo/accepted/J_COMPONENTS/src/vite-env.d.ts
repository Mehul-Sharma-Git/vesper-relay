/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** The API's public base URL (it ends up in the bundle; never a secret). Defaults to /api. */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
