/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Dev only: "1" serves synthetic fixtures instead of calling /api. Ignored in production builds. */
  readonly VITE_FIXTURES?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
