import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// 개발 서버는 화면만 낸다. API와 올린 사진은 Python 서버(server.py)로 넘긴다.
// 포트는 프로젝트 폴더의 .env에서 읽는다(.env.example 참고).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, fileURLToPath(new URL("..", import.meta.url)), "SKINARY_");
  const api = `http://127.0.0.1:${env.SKINARY_PORT || 8800}`;
  return {
    plugins: [react()],
    server: {
      host: "127.0.0.1",
      port: Number(env.SKINARY_WEB_PORT || 5173),
      strictPort: true,
      proxy: { "/api": api, "/uploads": api },
    },
  };
});
