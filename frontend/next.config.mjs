/** @type {import('next').NextConfig} */
const nextConfig = {
  // Emit a self-contained server bundle so the Docker image can run without the
  // full node_modules tree (see frontend/Dockerfile).
  output: "standalone",
  reactStrictMode: true,
};

export default nextConfig;
