import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

// The built page may load scripts, styles and data only from its own origin.
// A script that somehow reached the page from elsewhere would be refused, and
// the page cannot send the data to another host. The policy is added at build
// time only, because the dev server needs inline scripts for hot reload.
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "base-uri 'none'",
  "form-action 'none'",
].join('; ');

function contentSecurityPolicy(): Plugin {
  return {
    name: 'content-security-policy',
    apply: 'build',
    transformIndexHtml() {
      return [
        {
          tag: 'meta',
          attrs: { 'http-equiv': 'Content-Security-Policy', content: CONTENT_SECURITY_POLICY },
          injectTo: 'head-prepend',
        },
      ];
    },
  };
}

export default defineConfig({
  // Relative asset paths, so the files in dist/ work from any folder of a static host.
  base: './',
  plugins: [react(), contentSecurityPolicy()],
  // React and the chart library ship as one file of roughly 700 kB (about 200 kB gzipped).
  build: { chunkSizeWarningLimit: 900 },
});
