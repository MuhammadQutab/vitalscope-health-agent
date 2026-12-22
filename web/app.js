/* VitalScope shared script: 3D scenes, tilt cards, agent chat, carousel, health metrics lab. */
(function () {
  // Chat backends. Both agents speak the same request/reply format
  // (POST {action, sessionId, chatInput} -> {output}), so the page can use either one.
  //   n8n        : the n8n "client research agent" workflow
  //   langgraph  : the hosted Python LangGraph API (set its /chat URL below, e.g.
  //                "https://vitalscope-agent.onrender.com/chat"). Leave empty until it is deployed.
  var N8N_CHAT_URL = "https://mqutab03.app.n8n.cloud/webhook/5f02ad48-4ee8-42bb-bc92-724f3b1ef4ef/chat";
  var LANGGRAPH_CHAT_URL = "https://vitalscope-health-agent.vercel.app/chat";
  var BACKENDS = {
    n8n: { label: "n8n agent", url: N8N_CHAT_URL },
    langgraph: { label: "LangGraph agent", url: LANGGRAPH_CHAT_URL }
  };
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var hasThree = typeof THREE !== "undefined";

  function size(canvas) {
    var r = canvas.getBoundingClientRect();
    return { w: Math.max(1, r.width), h: Math.max(1, r.height) };
  }
  function makeRenderer(canvas) {
    var r = new THREE.WebGLRenderer({ canvas: canvas, alpha: true, antialias: true });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    return r;
  }
  function lights(scene) {
    scene.add(new THREE.AmbientLight(0xbfeee4, 0.55));
    var k = new THREE.DirectionalLight(0xffffff, 1.1); k.position.set(3, 4, 5); scene.add(k);
    var f = new THREE.PointLight(0xff6a55, 1.3, 20); f.position.set(-4, -2, 3); scene.add(f);
  }

  /* ---------- full-page floating shapes ---------- */
  function initStage() {
    var canvas = document.getElementById("stage");
    if (!canvas || !hasThree) return;
    var renderer = makeRenderer(canvas), scene = new THREE.Scene();
    var cam = new THREE.PerspectiveCamera(50, 1, 0.1, 100); cam.position.z = 12;
    lights(scene);
    var mats = [0x5be0c6, 0xff6a55, 0xffd36b].map(function (c) {
      return new THREE.MeshStandardMaterial({ color: c, roughness: 0.35, metalness: 0.4, transparent: true, opacity: 0.55 });
    });
    var geos = [new THREE.IcosahedronGeometry(0.6, 0), new THREE.TorusGeometry(0.5, 0.16, 12, 28), new THREE.OctahedronGeometry(0.55)];
    var items = [];
    for (var i = 0; i < 16; i++) {
      var m = new THREE.Mesh(geos[i % 3], mats[i % 3]);
      m.position.set((Math.random() - 0.5) * 26, (Math.random() - 0.5) * 16, -Math.random() * 8 - 1);
      m.userData = { s: 0.2 + Math.random() * 0.5, p: Math.random() * 6 };
      scene.add(m); items.push(m);
    }
    var mx = 0, my = 0;
    window.addEventListener("pointermove", function (e) { mx = e.clientX / window.innerWidth - 0.5; my = e.clientY / window.innerHeight - 0.5; });
    function resize() { renderer.setSize(window.innerWidth, window.innerHeight, false); cam.aspect = window.innerWidth / window.innerHeight; cam.updateProjectionMatrix(); }
    window.addEventListener("resize", resize); resize();
    function tick(t) {
      t *= 0.001;
      items.forEach(function (m) { m.rotation.x = t * m.userData.s; m.rotation.y = t * m.userData.s * 1.3; m.position.y += Math.sin(t + m.userData.p) * 0.003; });
      cam.position.x += (mx * 2 - cam.position.x) * 0.04; cam.position.y += (-my * 1.5 - cam.position.y) * 0.04; cam.lookAt(0, 0, 0);
      renderer.render(scene, cam);
      if (!reduce) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  /* ---------- hero: dumbbell + pulse ring ---------- */
  function initHero() {
    var canvas = document.getElementById("heroCanvas");
    if (!canvas || !hasThree) return;
    var renderer = makeRenderer(canvas), scene = new THREE.Scene();
    var cam = new THREE.PerspectiveCamera(40, 1, 0.1, 100); cam.position.set(0, 0.4, 8);
    lights(scene);
    var g = new THREE.Group(); scene.add(g);
    var steel = new THREE.MeshStandardMaterial({ color: 0xcfe6e1, metalness: 0.9, roughness: 0.2 });
    var coral = new THREE.MeshStandardMaterial({ color: 0xff6a55, metalness: 0.5, roughness: 0.3 });
    var dark = new THREE.MeshStandardMaterial({ color: 0x10303a, metalness: 0.6, roughness: 0.4 });
    var bar = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 4.2, 28), steel); bar.rotation.z = Math.PI / 2; g.add(bar);
    [-1, 1].forEach(function (s) {
      var big = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.05, 0.34, 48), coral); big.rotation.z = Math.PI / 2; big.position.x = s * 1.55; g.add(big);
      var mid = new THREE.Mesh(new THREE.CylinderGeometry(0.78, 0.78, 0.3, 48), dark); mid.rotation.z = Math.PI / 2; mid.position.x = s * 1.9; g.add(mid);
      var cap = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.4, 24), steel); cap.rotation.z = Math.PI / 2; cap.position.x = s * 2.2; g.add(cap);
    });
    g.rotation.set(0.35, -0.5, -0.25);
    var ring = new THREE.Mesh(new THREE.TorusGeometry(2.9, 0.035, 12, 120), new THREE.MeshBasicMaterial({ color: 0x5be0c6 }));
    ring.rotation.x = 1.25; scene.add(ring);
    var orb = new THREE.Mesh(new THREE.SphereGeometry(0.14, 20, 20), new THREE.MeshBasicMaterial({ color: 0xffd36b })); scene.add(orb);
    var pts = new Float32Array(240 * 3);
    for (var i = 0; i < 240; i++) { pts[i * 3] = (Math.random() - 0.5) * 12; pts[i * 3 + 1] = (Math.random() - 0.5) * 8; pts[i * 3 + 2] = (Math.random() - 0.5) * 6; }
    var pg = new THREE.BufferGeometry(); pg.setAttribute("position", new THREE.BufferAttribute(pts, 3));
    var dust = new THREE.Points(pg, new THREE.PointsMaterial({ color: 0x9fe9da, size: 0.03 })); scene.add(dust);
    var mx = 0, my = 0;
    canvas.parentElement.addEventListener("pointermove", function (e) { var r = canvas.getBoundingClientRect(); mx = (e.clientX - r.left) / r.width - 0.5; my = (e.clientY - r.top) / r.height - 0.5; });
    function resize() { var s = size(canvas); renderer.setSize(s.w, s.h, false); cam.aspect = s.w / s.h; cam.updateProjectionMatrix(); }
    window.addEventListener("resize", resize); resize();
    function tick(t) {
      t *= 0.001;
      g.rotation.y = -0.5 + t * 0.5 + mx * 0.8; g.rotation.x = 0.35 + my * 0.5; g.position.y = Math.sin(t * 1.3) * 0.18;
      ring.rotation.z = t * 0.4; orb.position.set(Math.cos(t * 1.1) * 2.9, Math.sin(t * 1.1) * 2.9 * Math.sin(1.25) * 0.98, Math.sin(t * 1.1) * 2.9 * Math.cos(1.25));
      dust.rotation.y = t * 0.03;
      renderer.render(scene, cam);
      if (!reduce) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  /* ---------- tilt cards ---------- */
  function initTilt() {
    document.querySelectorAll(".tilt").forEach(function (el) {
      el.addEventListener("pointermove", function (e) {
        var r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
        el.style.transform = "rotateY(" + x * 14 + "deg) rotateX(" + -y * 14 + "deg) translateZ(8px)";
      });
      el.addEventListener("pointerleave", function () { el.style.transform = ""; });
    });
  }

  /* ---------- chat ---------- */
  function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
  function inline(s) {
    s = esc(s);
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
    return s;
  }
  function md(text) {
    var out = [], list = false;
    String(text).split("\n").forEach(function (line) {
      var l = line.trim(), m;
      if (/^(\*|-)\s+/.test(l)) { if (!list) { out.push("<ul>"); list = true; } out.push("<li>" + inline(l.replace(/^(\*|-)\s+/, "")) + "</li>"); return; }
      if (list) { out.push("</ul>"); list = false; }
      if ((m = l.match(/^#{1,4}\s+(.*)/))) out.push("<h3>" + inline(m[1]) + "</h3>");
      else if (/^(\*\*\*|---)$/.test(l)) out.push("<hr>");
      else if (l) out.push("<p>" + inline(l) + "</p>");
    });
    if (list) out.push("</ul>");
    return out.join("");
  }
  function initChat() {
    var log = document.getElementById("log"), form = document.getElementById("composer"), input = document.getElementById("ask");
    if (!log || !form) return;
    var select = document.getElementById("agentSelect"), resetBtn = document.getElementById("resetNotes");
    var busy = false, backend = "n8n";

    function available(name) { return !!(name && BACKENDS[name] && BACKENDS[name].url); }
    function load(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }
    function save(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }
    function newId() { return "vs-" + Math.random().toString(36).slice(2) + Date.now().toString(36); }
    function sessionId(name) {            // one conversation (and one memory) per agent
      var key = "vs-sid-" + name, sid = load(key);
      if (!sid) { sid = newId(); save(key, sid); }
      return sid;
    }
    function apiBase() { return BACKENDS.langgraph.url.replace(/\/chat\/?$/, ""); }
    function add(cls, html) { var d = document.createElement("div"); d.className = "msg " + cls; d.innerHTML = html; log.appendChild(d); log.scrollTop = log.scrollHeight; return d; }
    function syncReset() { if (resetBtn) resetBtn.hidden = backend !== "langgraph"; }  // reset exists on the LangGraph API only

    var saved = load("vs-backend");
    backend = available(saved) ? saved : (available("langgraph") ? "langgraph" : "n8n");
    if (select) {
      select.value = backend;
      Object.keys(BACKENDS).forEach(function (name) {
        var opt = select.querySelector('option[value="' + name + '"]');
        if (opt && !available(name)) { opt.disabled = true; opt.textContent = BACKENDS[name].label + " (not set up yet)"; }
      });
      select.addEventListener("change", function () {
        if (busy) { select.value = backend; return; }
        backend = select.value; save("vs-backend", backend); syncReset();
        add("bot", "<p>Switched to the <strong>" + BACKENDS[backend].label + "</strong>. It keeps its own conversation and memory.</p>");
      });
    }
    syncReset();

    add("bot", "<p>Hi, I'm the VitalScope research agent. I can search the latest health news, explain concepts from Wikipedia, do the maths, check the date, keep your notes and run body metrics. Try the full challenge on the left.</p>");

    function send(text) {
      if (busy || !text.trim()) return;
      var target = backend;
      busy = true; if (select) select.disabled = true; add("me", esc(text)); input.value = "";
      var wait = add("bot", '<span class="typing"><i></i><i></i><i></i></span><div class="status">The ' + BACKENDS[target].label + ' is calling its tools. Longer tasks can take up to a minute, and the first reply after a quiet period can be slower.</div>');
      fetch(BACKENDS[target].url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "sendMessage", sessionId: sessionId(target), chatInput: text }) })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (d) { wait.innerHTML = md(d.output || d.text || "The agent returned an empty reply."); })
        .catch(function (e) { wait.innerHTML = "<p>Could not reach the " + BACKENDS[target].label + " (" + esc(String(e.message || e)) + "). Check that the agent service is running and that this page is allowed to call it.</p>"; })
        .then(function () { busy = false; if (select) select.disabled = false; log.scrollTop = log.scrollHeight; });
    }
    form.addEventListener("submit", function (e) { e.preventDefault(); send(input.value); });
    document.querySelectorAll("[data-ask]").forEach(function (b) { b.addEventListener("click", function () { send(b.getAttribute("data-ask")); }); });

    /* Reset saved notes (LangGraph API only: it asks for the admin key, ADMIN_KEY on the server). */
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (busy || !available("langgraph") || !confirm("Delete ALL saved notes? This cannot be undone.")) return;
        var key = load("vs-admin");
        if (!key) { key = prompt("Admin key:"); if (!key) return; }
        fetch(apiBase() + "/notes/reset", { method: "POST", headers: { "X-Admin-Key": key } })
          .then(function (r) {
            if (r.status === 403) { try { sessionStorage.removeItem("vs-admin"); } catch (e) {} throw new Error("wrong admin key"); }
            if (!r.ok) throw new Error("HTTP " + r.status);
            save("vs-admin", key);
            return r.json();
          })
          .then(function (d) { add("bot", "<p>Notes reset. " + d.deleted + " note(s) deleted.</p>"); })
          .catch(function (e) { add("bot", "<p>Could not reset the notes (" + esc(String(e.message || e)) + ").</p>"); });
      });
    }
  }

  /* ---------- tools carousel ---------- */
  function initCarousel() {
    var c = document.getElementById("carousel");
    if (!c) return;
    function step(d) { c.scrollBy({ left: d * Math.min(360, c.clientWidth * 0.8), behavior: reduce ? "auto" : "smooth" }); }
    document.getElementById("prev").addEventListener("click", function () { step(-1); });
    document.getElementById("next").addEventListener("click", function () { step(1); });
    c.addEventListener("keydown", function (e) { if (e.key === "ArrowRight") step(1); if (e.key === "ArrowLeft") step(-1); });
  }

  /* ---------- health metrics lab ---------- */
  function initLab() {
    var canvas = document.getElementById("gaugeCanvas");
    if (!canvas) return;
    var f = { w: document.getElementById("w"), h: document.getElementById("h"), a: document.getElementById("a"), s: document.getElementById("s"), l: document.getElementById("l") };
    var out = { bmi: document.getElementById("bmi"), cat: document.getElementById("cat"), bmr: document.getElementById("bmr"), tdee: document.getElementById("tdee"), water: document.getElementById("water") };
    var factors = { sedentary: 1.2, light: 1.375, moderate: 1.55, active: 1.725, very_active: 1.9 };
    var arcValue = 22.9, arcColor = 0x5be0c6, scene, cam, renderer, track, arc, orb, grp;
    function calc() {
      var w = +f.w.value, h = +f.h.value, a = +f.a.value;
      if (!(w > 0 && h > 0 && a > 0)) return;
      var bmi = w / Math.pow(h / 100, 2), cat = "Obese", col = 0xff6a55;
      if (bmi < 18.5) { cat = "Underweight"; col = 0xffd36b; } else if (bmi < 25) { cat = "Healthy weight"; col = 0x5be0c6; } else if (bmi < 30) { cat = "Overweight"; col = 0xffd36b; }
      var bmr = 10 * w + 6.25 * h - 5 * a + (f.s.value === "female" ? -161 : 5), tdee = bmr * factors[f.l.value];
      out.bmi.textContent = (Math.round(bmi * 10) / 10).toFixed(1); out.cat.textContent = cat;
      out.bmr.textContent = Math.round(bmr).toLocaleString() + " kcal"; out.tdee.textContent = Math.round(tdee).toLocaleString() + " kcal";
      out.water.textContent = (Math.round(w * 0.035 * 10) / 10).toFixed(1) + " L";
      arcValue = bmi; arcColor = col; if (hasThree && arc) rebuild();
    }
    function rebuild() {
      grp.remove(arc); arc.geometry.dispose();
      var frac = Math.max(0.04, Math.min(arcValue / 40, 1));
      arc = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.16, 20, 120, frac * Math.PI * 2), new THREE.MeshStandardMaterial({ color: arcColor, emissive: arcColor, emissiveIntensity: 0.35, roughness: 0.3 }));
      grp.add(arc);
    }
    if (hasThree) {
      renderer = makeRenderer(canvas); scene = new THREE.Scene(); cam = new THREE.PerspectiveCamera(40, 1, 0.1, 50); cam.position.set(0, 0, 6.2); lights(scene);
      grp = new THREE.Group(); scene.add(grp);
      track = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.1, 16, 100), new THREE.MeshStandardMaterial({ color: 0x1b4350, roughness: 0.6 })); grp.add(track);
      arc = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.16, 20, 120, 1), new THREE.MeshStandardMaterial({ color: arcColor })); grp.add(arc);
      orb = new THREE.Mesh(new THREE.IcosahedronGeometry(0.42, 1), new THREE.MeshStandardMaterial({ color: 0xff6a55, flatShading: true, metalness: 0.4, roughness: 0.3 })); scene.add(orb);
      var resize = function () { var s = size(canvas); renderer.setSize(s.w, s.h, false); cam.aspect = s.w / s.h; cam.updateProjectionMatrix(); };
      window.addEventListener("resize", resize); resize();
      var tick = function (t) { t *= 0.001; grp.rotation.x = 0.5 + Math.sin(t * 0.7) * 0.15; grp.rotation.y = Math.sin(t * 0.5) * 0.5; orb.rotation.y = t; orb.scale.setScalar(1 + Math.sin(t * 4) * 0.05); renderer.render(scene, cam); if (!reduce) requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
    }
    Object.keys(f).forEach(function (k) { f[k].addEventListener("input", calc); f[k].addEventListener("change", calc); });
    calc();
  }

  initStage(); initHero(); initTilt(); initChat(); initCarousel(); initLab();
})();
