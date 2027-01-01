"use strict";
// Telegram bots, per-course delivery, forum topics, on-demand sends and schedules.
window.StudyTelegram = ({ el, btn, box, row, p, info, detail, input, select, t, view, show, page, catalog }) => {
  let state = null, busy = false, note = "", bad = false;
  let editingBot = { label: "", token: "", defaultChatId: "" };
  let activeCourse = "";
  let draft = null;
  let detectedChats = [];
  let quickNotes = {};

  const WHY = {
    signin: () => t("Sign-in is required to configure Telegram bots. Start the server with STUDY_API_TOKEN or STUDY_AUTO_KEY=1.", "Hace falta iniciar sesión para configurar bots de Telegram. Arranca el servidor con STUDY_API_TOKEN o STUDY_AUTO_KEY=1."),
    token: () => t("That bot token does not look valid or Telegram rejected it. Copy it from @BotFather.", "Ese token no parece válido o Telegram lo ha rechazado. Cópialo desde @BotFather."),
    chat: () => t("Enter a numeric chat ID (for example 123456789 or -1001234567890 for a group).", "Introduce un chat_id numérico (por ejemplo 123456789 o -1001234567890 para un grupo)."),
    thread: () => t("The topic ID must be a positive number.", "El ID del tema debe ser un número positivo."),
    bot_missing: () => t("Choose a saved bot first.", "Elige primero un bot guardado."),
    course: () => t("That course is not available.", "Ese curso no está disponible."),
    time: () => t("Select at least one day and use HH:MM times separated by commas (max 8), for example: 09:00, 14:00, 20:00.", "Elige al menos un día y usa horas HH:MM separadas por comas (máx. 8), por ejemplo: 09:00, 14:00, 20:00."),
    timezone: () => t("Unknown timezone. Example: Europe/Madrid or UTC.", "Zona horaria desconocida. Ejemplo: Europe/Madrid o UTC."),
    resource: () => t("Choose at least one resource type to send.", "Elige al menos un tipo de recurso para enviar."),
    empty_note: () => t("Write a note before sending.", "Escribe una nota antes de enviar."),
    no_content: () => t("This course does not have content for that resource yet.", "Este curso todavía no tiene contenido para ese recurso."),
    no_topic: () => t("Telegram did not return a topic ID. Make sure the group has Topics enabled and the bot is admin with Manage Topics permission.", "Telegram no ha devuelto el ID del tema. Comprueba que el grupo tenga Temas activados y el bot sea admin con permiso de gestionar temas."),
    invalid: () => t("Some field is not valid. Check the form and try again.", "Algún campo no es válido. Revisa el formulario y vuelve a probar."),
  };

  const why = code => {
    if (WHY[code]) return WHY[code]();
    if (typeof code === "string" && code.startsWith("Telegram ")) return code;
    return t("It did not work. Check the bot settings and try again.", "No ha funcionado. Revisa los ajustes del bot y vuelve a probar.");
  };

  function cause(e) {
    const msg = String(e?.message || "");
    if (e instanceof TypeError || e?.name === "TimeoutError" || e?.name === "AbortError" || /Failed to fetch|Load failed|NetworkError/i.test(msg)) {
      return t("Needs a connection to the server.", "Necesita conexión con el servidor.");
    }
    if (msg === "Login required") return WHY.signin();
    return why(msg);
  }

  async function api(body) {
    const r = await fetch("/api/telegram", body
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(30000) }
      : { cache: "no-store", signal: AbortSignal.timeout(10000) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || "failed");
    return j;
  }

  const statusEl = el("p", "machine-note", "");
  statusEl.id = "tg-status";
  statusEl.setAttribute("role", "status");
  const syncStatus = () => {
    const cls = "machine-note" + (busy ? " working" : bad ? " bad" : "");
    if (statusEl.className !== cls) statusEl.className = cls;
    if (statusEl.textContent !== note) statusEl.textContent = note;
  };
  const paint = () => { if (page() === "telegram") show("telegram"); };
  const setDisabled = off => {
    if (page() !== "telegram") return;
    for (const b of view.querySelectorAll("button")) b.disabled = !!off;
  };

  async function run(text, body, done) {
    if (busy) return;
    busy = true; note = text; bad = false;
    syncStatus();
    setDisabled(true);
    try {
      const res = await api(body);
      if (res.bots) state = res;
      note = done ? done(res) : "";
      return res;
    } catch (e) {
      note = cause(e); bad = true;
      return null;
    } finally {
      busy = false;
      syncStatus();
      paint();
    }
  }

  const DAYS = () => [
    t("Mon", "L"), t("Tue", "M"), t("Wed", "X"), t("Thu", "J"),
    t("Fri", "V"), t("Sat", "S"), t("Sun", "D"),
  ];

  function openDraft(courseId) {
    activeCourse = courseId;
    const saved = state?.bindings?.[courseId];
    const bots = state?.bots || [];
    const firstBot = bots[0];
    if (saved) {
      draft = {
        courseId,
        botId: saved.botId || (firstBot?.id || ""),
        mode: saved.mode || "direct",
        chatId: saved.chatId || "",
        threadId: saved.threadId ? String(saved.threadId) : "",
        topicName: saved.topicName || "",
        enabled: saved.enabled !== false,
        lang: saved.lang || t("en", "es"),
        resources: {
          pills: !!saved.resources?.pills,
          quiz: !!saved.resources?.quiz,
          challenge: !!saved.resources?.challenge,
          pending: !!saved.resources?.pending,
        },
        schedule: {
          enabled: !!saved.schedule?.enabled,
          times: (saved.schedule?.times || ["09:00", "20:00"]).join(", "),
          days: Array.isArray(saved.schedule?.days) ? saved.schedule.days.slice() : [0, 1, 2, 3, 4, 5, 6],
          timezone: saved.schedule?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Madrid",
          quietStart: saved.schedule?.quietStart || "22:00",
          quietEnd: saved.schedule?.quietEnd || "08:00",
        },
      };
    } else {
      const courseInfo = (state?.courses || []).find(c => c.id === courseId);
      draft = {
        courseId,
        botId: firstBot?.id || "",
        mode: "direct",
        chatId: "",
        threadId: "",
        topicName: courseInfo?.title || courseId,
        enabled: true,
        lang: t("en", "es"),
        resources: { pills: true, quiz: true, challenge: true, pending: true },
        schedule: {
          enabled: false,
          times: "09:00, 14:00, 20:00",
          days: [0, 1, 2, 3, 4, 5, 6],
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Madrid",
          quietStart: "22:00",
          quietEnd: "08:00",
        },
      };
    }
    paint();
    view.querySelector("#tg-course-chat")?.closest(".card")?.scrollIntoView({ block: "start" });
  }

  function checkbox(label, checked, onChange, id) {
    const wrap = el("label", "row tg-check");
    const cb = el("input");
    cb.type = "checkbox";
    if (id) cb.id = id;
    cb.checked = !!checked;
    cb.onchange = () => onChange(cb.checked);
    wrap.append(cb, el("span", "", label));
    return wrap;
  }

  function botSection() {
    const bots = state.bots || [];
    const cards = bots.map(b => box(
      el("h3", "", b.label + (b.username ? ` (@${b.username})` : "")),
      info((b.hasToken ? t("Token saved on server", "Token guardado en el servidor") + " " + b.tokenHint : t("No token", "Sin token"))
        + (b.defaultChatId ? " · " + t("Default chat: ", "Chat por defecto: ") + b.defaultChatId : "")),
      row(
        btn(t("Verify", "Verificar"), () => run(t("Checking bot…", "Comprobando bot…"), { action: "verify_bot", botId: b.id }, r => t("Connected as @", "Conectado como @") + (r.username || b.username)), false, { disabled: busy }),
        btn(t("Detect chats", "Detectar chats"), async () => {
          const r = await run(t("Looking for recent chats…", "Buscando chats recientes…"), { action: "detect_chats", botId: b.id }, x => (x.chats?.length ? t("Found ", "Encontrados ") + x.chats.length + t(" chat(s).", " chat(s).") : t("No recent messages. Send /start to the bot in Telegram and try again.", "No hay mensajes recientes. Envía /start al bot en Telegram y prueba otra vez.")));
          if (r?.chats) { detectedChats = r.chats; paint(); }
        }, false, { disabled: busy }),
        b.defaultChatId ? btn(t("Send test", "Enviar prueba"), () => run(t("Sending test…", "Enviando prueba…"), { action: "test", botId: b.id, chatId: b.defaultChatId, lang: t("en", "es") }, () => t("Test message sent.", "Mensaje de prueba enviado.")), false, { disabled: busy }) : null,
        btn(t("Delete", "Borrar"), () => {
          if (confirm(t("Delete this bot and unbind its courses?", "¿Borrar este bot y desvincular sus cursos?"))) {
            run(t("Deleting…", "Borrando…"), { action: "delete_bot", botId: b.id }, () => t("Bot deleted.", "Bot borrado."));
          }
        }, false, { disabled: busy }),
      ),
    ));

    const labelIn = input(t("e.g. Study Bot", "p. ej. Bot de estudio"), editingBot.label, false, { id: "tg-bot-label", type: "text" });
    labelIn.oninput = () => { editingBot.label = labelIn.value; };
    const tokenIn = input("123456:ABC-DEF…", editingBot.token, false, { id: "tg-bot-token", type: "password" });
    tokenIn.autocomplete = "off";
    tokenIn.oninput = () => { editingBot.token = tokenIn.value; };
    const chatIn = input(t("Optional default chat_id (e.g. 123456789)", "chat_id por defecto opcional (p. ej. 123456789)"), editingBot.defaultChatId, false, { id: "tg-bot-chat", type: "text" });
    chatIn.oninput = () => { editingBot.defaultChatId = chatIn.value; };

    const detectedBox = detectedChats.length
      ? box(
        el("h4", "", t("Recent chats seen by your bot", "Chats recientes vistos por tu bot")),
        ...detectedChats.map(c => row(
          info(`${c.title} (${c.type}${c.isForum ? ", forum" : ""}) · ${c.chatId}`),
          btn(t("Use here", "Usar aquí"), () => {
            if (draft) {
              draft.chatId = c.chatId;
              if (c.isForum) draft.mode = "topic";
            } else {
              editingBot.defaultChatId = c.chatId;
            }
            paint();
          }, false),
        )),
      )
      : null;

    const addBox = box(
      el("h3", "", bots.length ? t("Add another bot", "Añadir otro bot") : t("1. Connect your Telegram bot", "1. Conecta tu bot de Telegram")),
      p(t("Create a bot with @BotFather in Telegram, paste its token here and optionally your private chat ID. Tokens stay only on the server (0600) and are never sent back to the browser.", "Crea un bot con @BotFather en Telegram, pega su token aquí y opcionalmente tu chat_id privado. Los tokens se guardan solo en el servidor (0600) y nunca se devuelven al navegador.")),
      labelIn,
      tokenIn,
      chatIn,
      row(btn(t("Save bot", "Guardar bot"), async () => {
        const res = await run(t("Verifying with Telegram…", "Verificando con Telegram…"), {
          action: "save_bot",
          label: editingBot.label,
          token: editingBot.token,
          defaultChatId: editingBot.defaultChatId,
        }, () => t("Bot saved and verified.", "Bot guardado y verificado."));
        if (res?.botId) {
          editingBot = { label: "", token: "", defaultChatId: "" };
          paint();
        }
      }, true, { id: "tg-bot-save", disabled: busy })),
    );

    return [
      ...cards,
      detectedBox,
      bots.length ? detail(t("Add another Telegram bot", "Añadir otro bot de Telegram"), addBox) : addBox,
    ];
  }

  function courseEditor() {
    if (!draft) return null;
    const bots = state.bots || [];
    const courseInfo = (state.courses || []).find(c => c.id === draft.courseId);
    const title = courseInfo?.title || draft.courseId;
    const botSel = select("Bot", bots.map(b => [b.id, b.label + (b.username ? ` (@${b.username})` : "")]), draft.botId, v => { draft.botId = v; }, { id: "tg-course-bot" });

    const modeDirect = btn(
      t("Same bot · direct chat", "Mismo bot · chat directo"),
      () => { draft.mode = "direct"; paint(); },
      draft.mode === "direct",
      { disabled: busy },
    );
    const modeTopic = btn(
      t("Private group with topics", "Grupo privado con temas"),
      () => { draft.mode = "topic"; paint(); },
      draft.mode === "topic",
      { disabled: busy },
    );

    const chatIn = input(
      draft.mode === "topic" ? t("Group chat_id (e.g. -1001234567890)", "chat_id del grupo (p. ej. -1001234567890)") : t("Chat ID (leave blank for bot default)", "chat_id (vacío = usar el del bot)"),
      draft.chatId,
      false,
      { id: "tg-course-chat", type: "text" },
    );
    chatIn.oninput = () => { draft.chatId = chatIn.value; };

    const topicNameIn = input(t("Topic name (e.g. RHCSA)", "Nombre del tema (p. ej. RHCSA)"), draft.topicName || title, false, { id: "tg-topic-name", type: "text" });
    topicNameIn.oninput = () => { draft.topicName = topicNameIn.value; };
    const threadIn = input(t("Topic thread_id (auto-filled when you create it)", "thread_id del tema (se rellena solo al crearlo)"), draft.threadId, false, { id: "tg-course-thread", type: "text" });
    threadIn.oninput = () => { draft.threadId = threadIn.value; };

    const topicGuide = draft.mode === "topic" ? box(
      info(t("Telegram does not allow bots to create groups directly. In Telegram: create a private group → enable Topics → add your bot as admin with Manage Topics → paste the group chat_id (or use Detect chats above) → click Create topic.", "Telegram no deja que un bot cree grupos solo. En Telegram: crea un grupo privado → activa Temas → añade tu bot como admin con Gestionar temas → pega el chat_id del grupo (o usa Detectar chats arriba) → pulsa Crear tema.")),
      topicNameIn,
      threadIn,
      row(btn(t("Create topic in Telegram", "Crear tema en Telegram"), async () => {
        const res = await run(t("Creating topic…", "Creando tema…"), {
          action: "create_topic",
          botId: draft.botId,
          chatId: draft.chatId,
          name: draft.topicName || title,
          courseId: draft.courseId,
        }, r => t("Topic created with ID ", "Tema creado con ID ") + r.threadId + ".");
        if (res?.threadId) {
          draft.threadId = String(res.threadId);
          paint();
        }
      }, false, { id: "tg-create-topic", disabled: busy })),
    ) : null;

    const langSel = select(t("Language", "Idioma"), [["es", "Español"], ["en", "English"]], draft.lang, v => { draft.lang = v; }, { id: "tg-course-lang" });

    const timesIn = input("09:00, 14:00, 20:00", draft.schedule.times, false, { id: "tg-sched-times", type: "text" });
    timesIn.oninput = () => { draft.schedule.times = timesIn.value; };
    const tzIn = input("Europe/Madrid", draft.schedule.timezone, false, { id: "tg-sched-tz", type: "text" });
    tzIn.oninput = () => { draft.schedule.timezone = tzIn.value; };
    const qStartIn = input("22:00", draft.schedule.quietStart, false, { id: "tg-quiet-start", type: "text" });
    qStartIn.oninput = () => { draft.schedule.quietStart = qStartIn.value; };
    const qEndIn = input("08:00", draft.schedule.quietEnd, false, { id: "tg-quiet-end", type: "text" });
    qEndIn.oninput = () => { draft.schedule.quietEnd = qEndIn.value; };

    const dayButtons = DAYS().map((lbl, idx) => {
      const on = draft.schedule.days.includes(idx);
      return btn(lbl, () => {
        const set = new Set(draft.schedule.days);
        if (set.has(idx)) set.delete(idx); else set.add(idx);
        draft.schedule.days = [...set].sort();
        paint();
      }, on, { disabled: busy });
    });

    const savePayload = () => ({
      action: "save_course",
      courseId: draft.courseId,
      botId: draft.botId,
      mode: draft.mode,
      chatId: draft.chatId,
      threadId: draft.threadId,
      topicName: draft.topicName,
      enabled: draft.enabled,
      lang: draft.lang,
      resources: draft.resources,
      schedule: {
        enabled: draft.schedule.enabled,
        times: draft.schedule.times,
        days: draft.schedule.days,
        timezone: draft.schedule.timezone,
        quietStart: draft.schedule.quietStart,
        quietEnd: draft.schedule.quietEnd,
      },
    });

    return box(
      el("h3", "", t("Configure: ", "Configurar: ") + title),
      bots.length > 1 ? row(el("span", "", t("Bot:", "Bot:")), botSel) : info(t("Using bot: ", "Usando bot: ") + (bots.find(b => b.id === draft.botId)?.label || "")),
      p(t("How should this course write in Telegram?", "¿Cómo quieres que escriba este curso en Telegram?")),
      row(modeDirect, modeTopic),
      chatIn,
      topicGuide,
      row(el("span", "", t("Language:", "Idioma:")), langSel),
      checkbox(t("Active", "Activo"), draft.enabled, v => { draft.enabled = v; }, "tg-course-enabled"),
      el("h4", "", t("What to receive", "Qué quieres recibir")),
      checkbox(t("Study pills & short notes", "Píldoras y apuntes sueltos"), draft.resources.pills, v => { draft.resources.pills = v; }, "tg-res-pills"),
      checkbox(t("Mini quizzes / flashcards", "Pequeños quizzes / tarjetas"), draft.resources.quiz, v => { draft.resources.quiz = v; }, "tg-res-quiz"),
      checkbox(t("Practical challenges / exercises", "Retos prácticos / ejercicios"), draft.resources.challenge, v => { draft.resources.challenge = v; }, "tg-res-challenge"),
      checkbox(t("Pending tasks & progress summary", "Tareas pendientes y progreso"), draft.resources.pending, v => { draft.resources.pending = v; }, "tg-res-pending"),
      el("h4", "", t("Schedule", "Horario automático")),
      checkbox(t("Send automatically on schedule", "Enviar automáticamente con horario"), draft.schedule.enabled, v => { draft.schedule.enabled = v; }, "tg-sched-on"),
      info(t("Times (HH:MM, comma-separated)", "Horas (HH:MM, separadas por comas)")),
      timesIn,
      row(...dayButtons),
      info(t("Timezone", "Zona horaria")),
      tzIn,
      info(t("Quiet hours (start / end)", "Horario de silencio (inicio / fin)")),
      row(qStartIn, qEndIn),
      row(
        btn(t("Save course settings", "Guardar ajustes del curso"), () => run(t("Saving…", "Guardando…"), savePayload(), () => t("Course saved.", "Curso guardado.")), true, { id: "tg-course-save", disabled: busy }),
        btn(t("Close", "Cerrar"), () => { draft = null; activeCourse = ""; paint(); }, false, { disabled: busy }),
        state.bindings?.[draft.courseId] ? btn(t("Unbind", "Desvincular"), () => {
          if (confirm(t("Remove Telegram delivery for this course?", "¿Quitar el envío a Telegram para este curso?"))) {
            run(t("Removing…", "Quitando…"), { action: "delete_course", courseId: draft.courseId }, () => { draft = null; activeCourse = ""; return t("Course unbound.", "Curso desvinculado."); });
          }
        }, false, { disabled: busy }) : null,
      ),
    );
  }

  function courseSection() {
    const courses = state.courses || [];
    const bots = state.bots || [];
    if (!bots.length) {
      return [box(info(t("Add a bot above first. Then you can assign any course to it (or to its own topic inside a private group).", "Añade primero un bot arriba. Después podrás asignarle cualquier curso (o un tema propio dentro de un grupo privado).")))];
    }
    if (!courses.length) {
      return [box(info(t("No courses found yet.", "Todavía no hay cursos disponibles.")))];
    }
    const items = courses.map(c => {
      const b = state.bindings?.[c.id];
      const bot = b ? bots.find(x => x.id === b.botId) : null;
      const summary = b
        ? (b.enabled ? t("Active", "Activo") : t("Paused", "Pausado"))
          + " · " + (bot?.label || b.botId)
          + (b.mode === "topic" && b.threadId ? ` · ${t("Topic", "Tema")} #${b.threadId}` : "")
          + (b.schedule?.enabled && b.schedule.times?.length ? ` · ${b.schedule.times.join(", ")}` : ` · ${t("Manual only", "Solo manual")}`)
        : t("Not connected yet", "Sin conectar todavía");
      const last = b?.lastSentAt
        ? info(t("Last sent: ", "Último envío: ") + new Date(b.lastSentAt * 1000).toLocaleString(document.documentElement.lang) + (b.lastKind ? ` (${b.lastKind})` : ""))
        : null;
      const err = b?.lastError ? el("p", "machine-note bad", b.lastError) : null;
      const noteIn = input(t("Quick note to send now…", "Nota rápida para enviar ahora…"), quickNotes[c.id] || "", false, { type: "text" });
      noteIn.oninput = () => { quickNotes[c.id] = noteIn.value; };
      const sendActions = b ? [
        row(
          btn(t("Send pill", "Enviar píldora"), () => run(t("Sending…", "Enviando…"), { action: "send", courseId: c.id, kind: "pill" }, () => t("Pill sent.", "Píldora enviada.")), false, { disabled: busy }),
          btn(t("Send quiz", "Enviar quiz"), () => run(t("Sending…", "Enviando…"), { action: "send", courseId: c.id, kind: "quiz" }, () => t("Quiz sent.", "Quiz enviado.")), false, { disabled: busy }),
          btn(t("Send challenge", "Enviar reto"), () => run(t("Sending…", "Enviando…"), { action: "send", courseId: c.id, kind: "challenge" }, () => t("Challenge sent.", "Reto enviado.")), false, { disabled: busy }),
          btn(t("Send pending", "Enviar pendientes"), () => run(t("Sending…", "Enviando…"), { action: "send", courseId: c.id, kind: "pending" }, () => t("Pending summary sent.", "Resumen de pendientes enviado.")), false, { disabled: busy }),
          btn(t("Test", "Probar"), () => run(t("Sending test…", "Enviando prueba…"), { action: "test", courseId: c.id }, () => t("Test sent.", "Prueba enviada.")), false, { disabled: busy }),
        ),
        row(
          noteIn,
          btn(t("Send note", "Enviar nota"), async () => {
            const r = await run(t("Sending note…", "Enviando nota…"), { action: "send", courseId: c.id, kind: "note", text: quickNotes[c.id] || "" }, () => t("Note sent.", "Nota enviada."));
            if (r?.ok) { quickNotes[c.id] = ""; paint(); }
          }, false, { disabled: busy }),
        ),
      ] : [];
      return box(
        el("h3", "", c.title),
        info(summary),
        last,
        err,
        row(btn(b ? t("Configure", "Configurar") : t("Connect to Telegram", "Conectar a Telegram"), () => openDraft(c.id), !b, { disabled: busy })),
        ...sendActions,
      );
    });
    return [courseEditor(), ...items];
  }

  return () => {
    if (!state) {
      if (catalog?.().updates === false) {
        return [box(
          p(WHY.signin()),
          row(Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" })),
        )];
      }
      api().then(j => { state = j; paint(); }).catch(e => {
        state = { loginBlocked: String(e?.message || "") === "Login required" };
        note = cause(e); bad = true; paint();
      });
      return [info(t("Loading…", "Cargando…"))];
    }
    if (state.loginBlocked) {
      syncStatus();
      return [box(
        statusEl,
        p(WHY.signin()),
        row(Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" })),
      )];
    }
    syncStatus();
    return [
      statusEl,
      ...botSection(),
      el("h2", "", t("2. Courses, content & schedule", "2. Cursos, contenido y horario")),
      ...courseSection(),
    ].filter(Boolean);
  };
};
