/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    const api = process.env.ORBIT_API_URL || "http://127.0.0.1:8010";
    return [
      {
        source: "/api/:path*",
        destination: `${api}/api/:path*`,
      },
    ];
  },
  poweredByHeader: false,
  reactStrictMode: true,
  output: "standalone",
};

export default nextConfig;
