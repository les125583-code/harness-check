export class NoteStore {
  #notes = new Map();
  #next = 1;

  add(text) {
    const clean = String(text ?? "").trim();
    if (!clean) throw new Error("text is required");
    if (clean.length > 500) throw new Error("text is longer than 500 characters");
    const note = { id: this.#next++, text: clean, created: new Date().toISOString() };
    this.#notes.set(note.id, note);
    return note;
  }

  list() {
    return [...this.#notes.values()];
  }

  remove(id) {
    return this.#notes.delete(Number(id));
  }
}
