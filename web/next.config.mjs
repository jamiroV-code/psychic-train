/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // deploy\build-web.ps1 builds into a staging folder (NEXT_DIST_DIR=.next-staging) while the
  // running server keeps serving .next; the folder is then renamed to .next. Unset = .next.
  distDir: process.env.NEXT_DIST_DIR || ".next",
};

export default nextConfig;
