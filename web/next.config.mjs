export default process.env.PAGES
  ? { output: "export", basePath: "/FraudShield", trailingSlash: true }
  : {
      output: "standalone",
      async rewrites() {
        return [
          {
            source: "/api/:path*",
            destination:
              (process.env.API_URL || "http://127.0.0.1:8100") + "/:path*",
          },
        ];
      },
    };
