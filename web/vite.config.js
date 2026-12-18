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
    // 3D 모델이 있는 스토리지 서버 주소만 화면 코드에 넣는다(.env의 다른 값, 특히 DB 비밀번호는 넣지 않는다).
    define: { __STORAGE_BASE_URL__: JSON.stringify(env.SKINARY_STORAGE_BASE_URL || "") },
    server: {
      host: "127.0.0.1",
      port: Number(env.SKINARY_WEB_PORT || 5173),
      strictPort: true,
      proxy: { "/api": api, "/uploads": api },
    },
  };
});
