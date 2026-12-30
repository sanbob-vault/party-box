import preact from '@preact/preset-vite';
import { resolve } from 'node:path';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [preact()],
  build: {
    rollupOptions: {
      input: {
        host: resolve(import.meta.dirname, 'host.html'),
        play: resolve(import.meta.dirname, 'play.html'),
      },
    },
  },
});
