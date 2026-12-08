import http from "node:http";
import { NoteStore } from "./lib/notes.js";

export function createServer(store = new NoteStore()) {
  return http.createServer(async (req, res) => {
    const send = (code, body) => {
      res.writeHead(code, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    };
    if (req.method === "GET" && req.url === "/notes") return send(200, store.list());
    if (req.method === "POST" && req.url === "/notes") {
      let raw = "";
      for await (const chunk of req) raw += chunk;
      try {
        return send(201, store.add(JSON.parse(raw || "{}").text));
      } catch (err) {
        return send(400, { error: err.message });
      }
    }
    const match = req.url.match(/^\/notes\/(\d+)$/);
    if (req.method === "DELETE" && match) return send(store.remove(match[1]) ? 204 : 404, {});
    return send(404, { error: "not found" });
  });
}

if (import.meta.url === `file://${process.argv[1].replace(/\\/g, "/")}` || process.argv[1]?.endsWith("server.js")) {
  const port = Number(process.env.PORT ?? 3000);
  createServer().listen(port, () => console.log(`notes-api on http://localhost:${port}`));
}
