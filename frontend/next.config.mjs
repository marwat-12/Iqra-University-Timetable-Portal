/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: { unoptimized: true },
  // NEXT_OUTPUT_EXPORT=1 produces a fully static site in `out/`
  // (used for the Render Static Site / any CDN hosting). All portal
  // data is fetched client-side from the FastAPI backend, so no
  // server-side rendering is required.
  ...(process.env.NEXT_OUTPUT_EXPORT === "1"
    ? { output: "export", trailingSlash: true }
    : {}),
};
export default nextConfig;
