import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "")
  const target = env.VITE_API_PROXY_TARGET || "http://localhost:8000"
  return {
    plugins: [react()],
    server: {
      host: "0.0.0.0",
      port: 5173,
      // Phone traffic arrives through a tunnel hostname, which Vite would otherwise reject.
      allowedHosts: true,
      proxy: {
        "/api": { target, changeOrigin: true },
        "/health": { target, changeOrigin: true },
      },
    },
  }
})
