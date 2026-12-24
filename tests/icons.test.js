"use strict";
// Every icon a page asks for exists, and a title gets the icon of what it talks about.
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const web = path.join(__dirname, "../core/web");
global.window = {};
require(path.join(web, "icons.js"));
const { StudyIcons: icons, StudyTopicIcon: about } = window;

test("no page asks for an icon that does not exist", () => {
  const files = ["app.js", "academy.js", "flow.js", "study-features.js", "survey.js", "finder.js", "portable/app.js", "portable/modules.js", "portable/machines.js", "portable/backup.js"].filter(f => fs.existsSync(path.join(web, f)));
  const asked = files.flatMap(f => [...fs.readFileSync(path.join(web, f), "utf8").matchAll(/\bicon\("([\w-]+)"/g)].map(m => m[1]));
  asked.push(...[...fs.readFileSync(path.join(web, "academy.js"), "utf8").matchAll(/^\s*(?:const steps = \[)?\s*\["(\w+)", t\(/gm)].map(m => m[1]));
  for (const name of ["folder", "coverage", "reference", "check"]) assert.ok(asked.includes(name), name);
  assert.ok(asked.length > 10);
  assert.deepEqual([...new Set(asked)].filter(x => !icons[x]), []);
});
test("the icon of a title says what it is about", () => {
  const cases = {
    "Managing Files with Command-line Tools": "folder", "Create Links Between Files": "link", "Matching File Names with Shell Expansions": "wildcard",
    "Edit Text Files from the Command Line": "pencil", "Managing Local User Accounts": "users", "Gain Superuser Access": "crown", "Manage User Passwords": "password",
    "Manage File Permissions from the Command Line": "key", "Manage SSH Host Keys": "key", "Registering Systems for Red Hat Support": "badge",
    "Introduction to Red Hat Enterprise Linux": "compass", "Introduction to Networking": "globe", "Control System Services": "service", "Locate Files on a File System": "tutor",
    "Usuarios y permisos": "users", "Montar un disco": "usb", "Copiar ficheros": "folder", "Configurar la red": "globe",
  };
  for (const [title, name] of Object.entries(cases)) assert.equal(about(title, "none"), name, title);
  assert.equal(about("Something else entirely", "labs"), "labs");
});
const course = path.join(__dirname, "../courses/rhcsa/data");
test("every section of the course gets a drawing", { skip: !fs.existsSync(course) }, () => {
  for (const track of ["rh124", "rh134"]) for (const ch of JSON.parse(fs.readFileSync(path.join(course, `${track}.json`))).chapters)
    for (const s of [ch, ...ch.sections]) assert.ok(icons[about(s.title, "chapters")], s.title);
});
