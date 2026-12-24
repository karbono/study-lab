"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const web = path.join(__dirname, "../core/web");
const box = { window: {}, document: {} };
vm.createContext(box);
vm.runInContext(fs.readFileSync(web + "/photos.js", "utf8"), box);
const P = box.window.StudyPhotos;
const id = (title, extra = {}) => P.cover({ id: "x", title, ...extra }).id;

test("every photo has its two sizes, its author and its licence", () => {
  const files = new Set(fs.readdirSync(web + "/portable/photos"));
  for (const [k, x] of Object.entries(P.list)) {
    assert.ok(files.delete(k + ".webp") && files.delete(k + "-s.webp"), k);
    assert.equal(x.length, 7, k);
    assert.ok(x.every(y => typeof y === "string" && y), k);
    assert.match(x[0], /^\d+% \d+%$/);
    assert.match(x[5], /^(CC0|CC BY(-SA)? \d\.\d|Public domain)$/, k);
    assert.match(x[6], /^https:\/\/commons\.wikimedia\.org\/wiki\/File:/);
    assert.ok(fs.statSync(`${web}/portable/photos/${k}-s.webp`).size < 70000, k + " is light enough for a phone");
  }
  assert.deepEqual([...files], [], "no photo without credits");
});
test("known subjects get a photo everybody recognises", () => {
  assert.deepEqual(["RHCSA 10", "LPIC-1 · Examen 101", "Kubernetes desde cero", "Docker", "Inglés B2", "Anatomía humana"].map(x => id(x)),
    ["redhat", "tux", "kubernetes", "docker", "dictionary", "stethoscope"]);
  assert.equal(P.subject({ title: "LPIC-1" }), true);
  assert.equal(P.subject({ title: "Cocina" }), false);
});
test("what the learner chose always wins, and the material beats a generic photo", () => {
  assert.equal(id("Docker", { cover: { photo: "piano", focus: "1% 2%" } }), "piano");
  assert.equal(P.cover({ title: "Docker", cover: { file: "/portable/covers/x/own-1.jpg" } }).file, "/portable/covers/x/own-1.jpg");
  assert.equal(id("Docker", { cover: { file: "/f", found: true } }), "docker");
  assert.equal(P.cover({ id: "x", title: "Encaje de bolillos", cover: { file: "/f", found: true } }).file, "/f");
  assert.ok(["desk", "library", "lecture"].includes(id("Encaje de bolillos")));
  assert.ok(P.list[id("Docker", { cover: { photo: "no-existe" } })]);
  assert.ok(P.list[P.cover(null).id]);
});
test("the word every chapter repeats does not decide its topic", () => {
  const names = ["Kubernetes Volumes", "Kubernetes Service Discovery", "Kubernetes Ingress", "Kubernetes Secrets", "Deployments", "Kubernetes RBAC"];
  const groups = P.topics(names.map((title, i) => ({ id: "u" + i, title })), { title: "Kubernetes" });
  assert.deepEqual([...groups].map(g => g.id), ["storage", "running", "network", "security", "containers", "users"]);
});

test("topics keep every chapter once, with the introduction first", () => {
  const units = ["Bienvenida", "Arranque del sistema", "Particiones del disco", "Permisos de los archivos", "Procesos", "Despedida"].map((title, i) => ({ id: "u" + i, title }));
  const groups = P.topics(units, { title: "LPIC-1" });
  assert.equal(groups[0].id, "intro");
  assert.equal(groups.at(-1).id, "other");
  assert.deepEqual([...groups].flatMap(g => [...g.units]).map(u => u.id).sort(), units.map(u => u.id));
  assert.ok(groups.every(g => P.list[g.photo.id]));
  assert.equal(P.topics(units.slice(0, 3), { title: "LPIC-1" }), null, "a short course needs no topics");
  assert.equal(P.topics(units, { title: "Cocina" }), null, "topics of computing only");
});
test("a word inside another one, or a brand, does not decide the photo", () => {
  const topic = title => P.topics([title, "Arranque", "Permisos", "Procesos", "Discos", "Paquetes"].map((x, i) => ({ id: "u" + i, title: x })), { title: "LPIC-1" }).find(g => [...g.units].some(u => u.id === "u0")).id;
  assert.notEqual(topic("Introducción a Red Hat"), "network");
  assert.equal(topic("Configurar la red"), "network");
  assert.notEqual(topic("Looking at people"), "running");
  assert.equal(topic("El comando at"), "running");
  assert.notEqual(id("Virtual machines"), id("Chino para principiantes"));
});
