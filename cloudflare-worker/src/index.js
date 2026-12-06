export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("Method not allowed", { status: 405 });
    if (!env.APP_TOKEN || request.headers.get("Authorization") !== `Bearer ${env.APP_TOKEN}`) {
      return new Response("Unauthorized", { status: 401 });
    }

    const url = new URL(request.url);
    const match = url.pathname.match(/^\/v1\/models\/([a-zA-Z0-9._-]+):generateContent$/);
    if (!match) return new Response("Not found", { status: 404 });
    if (!env.GEMINI_API_KEY) return new Response("Worker is missing GEMINI_API_KEY", { status: 500 });

    const upstream = `https://generativelanguage.googleapis.com/v1beta/models/${match[1]}:generateContent?key=${encodeURIComponent(env.GEMINI_API_KEY)}`;
    const response = await fetch(upstream, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: await request.text(),
    });
    return new Response(response.body, {
      status: response.status,
      headers: { "Content-Type": response.headers.get("Content-Type") || "application/json" },
    });
  },
};
