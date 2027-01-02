import { fileURLToPath } from 'node:url';

const projectRoot = fileURLToPath(new URL('.', import.meta.url));

const securityHeaders = [
  {
    key: 'X-Content-Type-Options',
    value: 'nosniff',
  },
  {
    key: 'Referrer-Policy',
    value: 'strict-origin-when-cross-origin',
  },
  {
    key: 'Permissions-Policy',
    value: 'camera=(), microphone=(), geolocation=()',
  },
];

const immutableAssetHeaders = [
  {
    key: 'Cache-Control',
    value: 'public, max-age=31536000, immutable',
  },
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  // The Webpack fallback must also work where child-process stdout is unavailable.
  ...(process.env.npm_lifecycle_event === 'build:webpack' && {
    experimental: { useTypeScriptCli: false },
  }),
  compress: true,
  poweredByHeader: false,
  turbopack: {
    root: projectRoot,
  },
  images: {
    formats: ['image/avif', 'image/webp'],
    minimumCacheTTL: 86400,
    remotePatterns: [
      {
        protocol: 'https',
        hostname: 'vietcap-documents.s3.ap-southeast-1.amazonaws.com',
        pathname: '/sentiment/logo/**',
      },
    ],
  },
  // Local development only: production browsers call the public API host directly.
  async rewrites() {
    if (process.env.NODE_ENV !== 'development') return [];
    const backend = (process.env.BACKEND_API_URL_LOCAL || 'http://127.0.0.1:8000/api').replace(/\/+$/, '');
    // /api/master has a route of its own, which also serves production.
    return [{ source: '/api/:path((?!master/).*)', destination: `${backend}/:path*` }];
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: securityHeaders,
      },
      {
        // The owner's private page.
        source: '/:lang(vi|en|cn)/master',
        headers: [
          { key: 'X-Robots-Tag', value: 'noindex, nofollow' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Cloudflare-CDN-Cache-Control', value: 'no-store' },
        ],
      },
      {
        source: '/ticker_data.json',
        headers: [
          {
            key: 'Cache-Control',
            value: 'public, max-age=3600, stale-while-revalidate=86400',
          },
        ],
      },
      {
        source: '/etf-logos/:path*',
        headers: [{ key: 'Cache-Control', value: 'public, max-age=86400, stale-while-revalidate=604800' }],
      },
      {
        source: '/fund-logos/:path*',
        headers: [...immutableAssetHeaders, { key: 'Cloudflare-CDN-Cache-Control', value: 'public, max-age=31536000, immutable' }],
      },
      {
        source: '/crypto-logos/:path*',
        headers: [...immutableAssetHeaders, { key: 'Cloudflare-CDN-Cache-Control', value: 'public, max-age=31536000, immutable' }],
      },
      {
        source: '/market-logos/:path*',
        headers: immutableAssetHeaders,
      },
      {
        source: '/favicon.ico',
        headers: immutableAssetHeaders,
      },
      {
        source: '/favicon-16x16.png',
        headers: immutableAssetHeaders,
      },
      {
        source: '/favicon-32x32.png',
        headers: immutableAssetHeaders,
      },
      {
        source: '/apple-touch-icon.png',
        headers: immutableAssetHeaders,
      },
      {
        source: '/android-chrome-192x192.png',
        headers: immutableAssetHeaders,
      },
      {
        source: '/android-chrome-512x512.png',
        headers: immutableAssetHeaders,
      },
    ]
  },
};

export default nextConfig;
