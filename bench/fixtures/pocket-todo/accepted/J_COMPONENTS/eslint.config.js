import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "storybook-static", "test-results", "playwright-report", "coverage"] },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    languageOptions: {
      globals: globals.browser,
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { "react-hooks": reactHooks, "react-refresh": reactRefresh },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["error", { allowConstantExport: true }],
      // The phone opens the app over plain http on the laptop's IP, which is not a secure
      // context: these APIs are undefined there, so code that uses them breaks only on the phone.
      "no-restricted-properties": [
        "error",
        ...[
          ["crypto", "randomUUID"],
          ["crypto", "subtle"],
          ["navigator", "clipboard"],
          ["navigator", "serviceWorker"],
          ["navigator", "share"],
          ["navigator", "credentials"],
          ["navigator", "storage"],
        ].map(([object, property]) => ({
          object,
          property,
          message: `${object}.${property} needs a secure context (HTTPS or localhost); the phone opens the app over plain http on the laptop's IP.`,
        })),
      ],
    },
  },
  {
    files: ["**/*.js", "**/*.mjs"],
    extends: [js.configs.recommended],
    languageOptions: { globals: globals.node },
  },
);
