/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  async rewrites() {
    return [
      {
        source: '/proxy/:path*',
        destination: `${process.env.API_URL || 'http://fastapi:8000'}/:path*`,
      },
    ]
  },
}
module.exports = nextConfig
