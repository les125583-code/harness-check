import { test } from "node:test";
import assert from "node:assert/strict";
import { NoteStore } from "../lib/notes.js";
import { createServer } from "../server.js";

test("adds and lists notes", () => {
  const store = new NoteStore();
  store.add("first");
  store.add("  second  ");
  assert.deepEqual(store.list().map((n) => n.text), ["first", "second"]);
});

test("rejects empty and long text", () => {
  const store = new NoteStore();
  assert.throws(() => store.add("   "), /required/);
  assert.throws(() => store.add("x".repeat(501)), /longer than 500/);
});

test("removes by id", () => {
  const store = new NoteStore();
  const note = store.add("bye");
  assert.equal(store.remove(note.id), true);
  assert.equal(store.remove(note.id), false);
});

test("HTTP round trip", async () => {
  const server = createServer().listen(0);
  const { port } = server.address();
  const base = `http://localhost:${port}`;
  const created = await fetch(`${base}/notes`, { method: "POST", body: JSON.stringify({ text: "hi" }) });
  assert.equal(created.status, 201);
  const list = await (await fetch(`${base}/notes`)).json();
  assert.equal(list.length, 1);
  server.close();
});
