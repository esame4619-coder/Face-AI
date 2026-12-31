import { DurableObject } from "cloudflare:workers";

const TTL_SECONDS = 180;
const MAX_WORKERS = 64;
const MAX_PROXY_BYTES = 90 * 1024 * 1024;
const CAPABILITIES = new Set([
  "faceswap-image", "faceswap-video", "video-detect", "enhance",
  "voice", "songs", "shorts", "voice-effects",
]);
const ROUTES = {
  "/api/faceswap": "faceswap-image",
  "/api/video-faces": "video-detect",
  "/api/faceswap-video": "faceswap-video",
  "/api/enhance": "enhance",
  "/api/voice-clone": "voice",
  "/api/generate-song": "songs",
  "/api/shorts/render": "shorts",
  "/api/change-voice": "voice-effects",
};
const TOOL_CAPABILITIES = {
  faceswap_image: ["faceswap-image"],
  faceswap_video: ["faceswap-video"],
  voice_clone: ["voice"],
  voice_effects: ["voice-effects"],
  music_generation: ["songs"],
  image_enhance: ["enhance"],
  shorts_render: ["shorts"],
};

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", ...headers },
  });
}
function unauthorized() { return json({ detail: "Unauthorized" }, 401); }
function safeName(value) {
  return typeof value === "string" && /^[A-Za-z0-9][A-Za-z0-9_.-]{1,63}$/.test(value);
}
function cleanWorkerUrl(value) {
  let url;
  try { url = new URL(String(value || "")); } catch { return null; }
  if (url.protocol !== "https:" || !url.hostname || url.username || url.password ||
      url.search || url.hash || url.hostname === "localhost" ||
      url.hostname.endsWith(".localhost") || url.hostname.endsWith(".local") || url.hostname.includes(":") ||
      /^(127\.|10\.|192\.168\.|169\.254\.|172\.(1[6-9]|2\d|3[01])\.)/.test(url.hostname)) {
    return null;
  }
  return url.origin;
}
function constantTimeEqual(left, right) {
  if (typeof left !== "string" || typeof right !== "string") return false;
  let difference = left.length ^ right.length;
  const length = Math.max(left.length, right.length);
  for (let i = 0; i < length; i++) {
    difference |= (left.charCodeAt(i % Math.max(1, left.length)) || 0) ^
      (right.charCodeAt(i % Math.max(1, right.length)) || 0);
  }
  return difference === 0;
}
function authMatches(request, expected) {
  const value = request.headers.get("authorization") || "";
  return Boolean(expected && constantTimeEqual(value, `Bearer ${expected}`));
}
function cors(response) {
  const headers = new Headers(response.headers);
  headers.set("access-control-allow-origin", "*");
  headers.set("access-control-allow-methods", "GET,POST,OPTIONS");
  headers.set("access-control-allow-headers", "authorization,content-type,x-worker-registration-token");
  headers.set("access-control-max-age", "86400");
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") return cors(new Response(null, { status: 204 }));
    const id = env.REGISTRY.idFromName("general-ai-global-registry");
    const stub = env.REGISTRY.get(id);
    return cors(await stub.fetch(request));
  },
};

export class WorkerRegistry extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    const sql = this.ctx.storage.sql;
    sql.exec("CREATE TABLE IF NOT EXISTS workers (name TEXT PRIMARY KEY, url TEXT NOT NULL, api_key TEXT NOT NULL, capabilities TEXT NOT NULL, daily_jobs INTEGER NOT NULL, last_seen INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1)");
    sql.exec("CREATE TABLE IF NOT EXISTS usage (worker TEXT NOT NULL, day TEXT NOT NULL, jobs INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(worker, day))");
    sql.exec("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)");
    sql.exec("INSERT OR IGNORE INTO metadata(key, value) VALUES ('cursor', '0')");
  }

  async fetch(request) {
    const url = new URL(request.url);
    const path = url.pathname;
    if (path === "/health" || path === "/") {
      return json({ status: "online", app: "General AI", manager: "Cloudflare Durable Control Plane", persistent_registry: true });
    }
    if (path === "/backend-discovery.json") {
      return json({ status: "online", manager_url: url.origin, provider: "cloudflare-workers" }, 200, { "cache-control": "no-store" });
    }
    if (path === "/pool/register" && request.method === "POST") return this.register(request);
    const heartbeat = path.match(/^\/pool\/workers\/([A-Za-z0-9_.-]{2,64})\/heartbeat$/);
    if (heartbeat && request.method === "POST") return this.heartbeat(request, heartbeat[1]);

    if (!authMatches(request, this.env.API_KEY)) return unauthorized();
    if (path === "/api/capabilities" && request.method === "GET") return this.capabilities();
    if (path === "/pool/registry" && request.method === "GET") return this.registryStatus();
    if (path === "/pool/status" && request.method === "GET") return this.poolStatus();
    if (path === "/api/audio-engines/status" && request.method === "GET") return this.audioStatus();

    const capability = ROUTES[path];
    if (capability && request.method === "POST") {
      if (path === "/api/generate-song") return this.generateSong(request);
      return this.dispatch(request, capability, path);
    }
    return json({ detail: "Not found" }, 404);
  }

  async register(request) {
    if (!authMatches(new Request(request.url, { headers: { authorization: `Bearer ${request.headers.get("x-worker-registration-token") || ""}` } }), this.env.WORKER_REGISTRATION_TOKEN)) return unauthorized();
    let payload;
    try { payload = await request.json(); } catch { return json({ detail: "Invalid JSON" }, 400); }
    const name = String(payload?.name || "").trim();
    const workerUrl = cleanWorkerUrl(payload?.url);
    const key = typeof payload?.api_key === "string" ? payload.api_key.trim() : "";
    const caps = payload?.capabilities;
    const quota = Number(payload?.daily_jobs);
    if (!safeName(name) || !workerUrl || key.length > 512 ||
        !Array.isArray(caps) || !caps.length || caps.length > CAPABILITIES.size ||
        caps.some((cap) => typeof cap !== "string" || !CAPABILITIES.has(cap)) ||
        !Number.isInteger(quota) || quota < 1 || quota > 10000) {
      return json({ detail: "Invalid worker registration payload" }, 400);
    }
    const sql = this.ctx.storage.sql;
    const now = Math.floor(Date.now() / 1000);
    const normalizedCapabilities = [...new Set(caps)];
    let capacityReached = false;

    // Keep the capacity check and upsert in one synchronous SQLite transaction.
    // Otherwise simultaneous registrations can all observe the same free slot
    // and permanently exceed MAX_WORKERS.
    this.ctx.storage.transactionSync(() => {
      const existing = sql.exec(
        "SELECT name FROM workers WHERE name = ?", name
      ).toArray().length > 0;
      const count = sql.exec(
        "SELECT COUNT(*) AS n FROM workers WHERE enabled = 1"
      ).toArray()[0].n;
      if (!existing && count >= MAX_WORKERS) {
        capacityReached = true;
        return;
      }
      sql.exec(
        "INSERT INTO workers(name,url,api_key,capabilities,daily_jobs,last_seen,enabled) VALUES(?,?,?,?,?,?,1) " +
        "ON CONFLICT(name) DO UPDATE SET url=excluded.url,api_key=excluded.api_key,capabilities=excluded.capabilities,daily_jobs=excluded.daily_jobs,last_seen=excluded.last_seen,enabled=1",
        name, workerUrl, key, JSON.stringify(normalizedCapabilities), quota, now
      );
    });
    if (capacityReached) return json({ detail: "Worker capacity reached" }, 409);
    return json({ name, registered: true, last_seen: new Date(now * 1000).toISOString(), capabilities: normalizedCapabilities });
  }

  async heartbeat(request, name) {
    const token = request.headers.get("x-worker-registration-token") || "";
    if (!this.env.WORKER_REGISTRATION_TOKEN || !constantTimeEqual(token, this.env.WORKER_REGISTRATION_TOKEN)) return unauthorized();
    const now = Math.floor(Date.now() / 1000);
    const result = this.ctx.storage.sql.exec(
      "UPDATE workers SET last_seen = ? WHERE name = ? AND enabled = 1", now, name
    );
    if (result.rowsWritten !== 1) return json({ detail: "Worker is not registered" }, 404);
    return json({ name, heartbeat: "accepted", last_seen: new Date(now * 1000).toISOString() });
  }

  rows(capability = null) {
    const now = Math.floor(Date.now() / 1000);
    const rows = this.ctx.storage.sql.exec(
      "SELECT name,url,api_key,capabilities,daily_jobs,last_seen FROM workers WHERE enabled=1 ORDER BY name"
    ).toArray();
    return rows.filter((row) => now - row.last_seen <= TTL_SECONDS)
      .map((row) => ({ ...row, capabilities: JSON.parse(row.capabilities) }))
      .filter((row) => !capability || row.capabilities.includes(capability));
  }

  async registryStatus() {
    const all = this.ctx.storage.sql.exec(
      "SELECT name,url,capabilities,daily_jobs,last_seen FROM workers WHERE enabled=1 ORDER BY name"
    ).toArray();
    const now = Math.floor(Date.now() / 1000);
    const workers = all.map((row) => ({
      name: row.name, url: row.url, capabilities: JSON.parse(row.capabilities),
      daily_jobs: row.daily_jobs, last_seen: new Date(row.last_seen * 1000).toISOString(),
      online: now - row.last_seen <= TTL_SECONDS,
    }));
    return json({ registered: workers.length, online: workers.filter((w) => w.online).length, heartbeat_ttl_seconds: TTL_SECONDS, workers });
  }

  async probe(worker) {
    try {
      const response = await fetch(worker.url + "/health", {
        headers: worker.api_key ? { authorization: `Bearer ${worker.api_key}` } : {},
        signal: AbortSignal.timeout(7000),
      });
      if (!response.ok) return false;
      return (await response.json()).status === "online";
    } catch { return false; }
  }

  async usedToday(name) {
    const day = new Date().toISOString().slice(0, 10);
    const row = this.ctx.storage.sql.exec("SELECT jobs FROM usage WHERE worker=? AND day=?", name, day).toArray()[0];
    return row ? row.jobs : 0;
  }

  reserve(name, limit) {
    const day = new Date().toISOString().slice(0, 10);
    let reserved = false;
    this.ctx.storage.transactionSync(() => {
      const row = this.ctx.storage.sql.exec("SELECT jobs FROM usage WHERE worker=? AND day=?", name, day).toArray()[0];
      const used = row ? row.jobs : 0;
      if (limit > 0 && used >= limit) return;
      this.ctx.storage.sql.exec(
        "INSERT INTO usage(worker,day,jobs) VALUES(?,?,1) ON CONFLICT(worker,day) DO UPDATE SET jobs=jobs+1",
        name, day
      );
      reserved = true;
    });
    return { reserved, day };
  }

  refund(name, day) {
    this.ctx.storage.sql.exec("UPDATE usage SET jobs=MAX(0,jobs-1) WHERE worker=? AND day=?", name, day);
  }

  async poolStatus() {
    const workers = this.rows();
    const status = await Promise.all(workers.map(async (worker) => {
      const [online, used] = await Promise.all([this.probe(worker), this.usedToday(worker.name)]);
      return {
        name: worker.name, capabilities: worker.capabilities, online, health_state: online ? "healthy" : "unreachable",
        jobs_used_today: used, daily_jobs_limit: worker.daily_jobs,
        available_by_quota: used < worker.daily_jobs,
        accepting_new_jobs: online && used < worker.daily_jobs,
      };
    }));
    const ready = status.filter((item) => item.accepting_new_jobs).length;
    return json({
      configured: workers.length, active_scheduled: workers.length,
      healthy_active: status.filter((item) => item.online).length,
      ready_active: ready, minimum_active_required: 1,
      coverage_gap: ready === 0, heartbeat_ttl_seconds: TTL_SECONDS, workers: status,
    });
  }

  async capabilities() {
    const workers = this.rows();
    const health = await Promise.all(workers.map(async (worker) => {
      const [online, used] = await Promise.all([
        this.probe(worker), this.usedToday(worker.name),
      ]);
      const availableByQuota = used < worker.daily_jobs;
      return { worker, online, availableByQuota, ready: online && availableByQuota };
    }));
    const online = health.filter((item) => item.online);
    const ready = health.filter((item) => item.ready).map((item) => item.worker);
    const counts = {};
    for (const cap of CAPABILITIES) counts[cap] = ready.filter((w) => w.capabilities.includes(cap)).length;
    const tools = {};
    for (const [tool, caps] of Object.entries(TOOL_CAPABILITIES)) tools[tool] = caps.some((cap) => counts[cap] > 0);
    return json({
      manager: "online",
      registered_workers: this.ctx.storage.sql.exec("SELECT COUNT(*) AS n FROM workers WHERE enabled=1").toArray()[0].n,
      online_workers: online.length, ready_workers: ready.length,
      worker_capacity: MAX_WORKERS, workers_by_capability: counts,
      local_engines: { facefusion: false, enhance: false, ffmpeg: false }, tools,
    });
  }

  async audioStatus() {
    const voice = this.rows("voice");
    const songs = this.rows("songs");
    const probeAll = async (items) => Promise.all(items.map(async (worker) => {
      const [online, used] = await Promise.all([
        this.probe(worker), this.usedToday(worker.name),
      ]);
      return {
        name: worker.name, online, available_by_quota: used < worker.daily_jobs,
        ready: online && used < worker.daily_jobs,
      };
    }));
    const [voiceState, songState] = await Promise.all([probeAll(voice), probeAll(songs)]);
    return json({
      voice_clone: {
        configured: voice.length > 0,
        online: voiceState.some((worker) => worker.online),
        ready: voiceState.some((worker) => worker.ready),
        dynamic_workers_registered: voice.length,
        dynamic_workers_online: voiceState.filter((worker) => worker.online).length,
        dynamic_workers_ready: voiceState.filter((worker) => worker.ready).length,
        engine: "Chatterbox-Multilingual",
      },
      music_generation: {
        configured: songs.length > 0,
        online: songState.some((worker) => worker.online),
        ready: songState.some((worker) => worker.ready),
        dynamic_workers_registered: songs.length,
        dynamic_workers_online: songState.filter((worker) => worker.online).length,
        dynamic_workers_ready: songState.filter((worker) => worker.ready).length,
        engine: "ACE-Step-1.5",
      },
    });
  }

  async dispatch(request, capability, path) {
    const candidates = this.rows(capability);
    if (!candidates.length) return json({ detail: `No online worker registered for ${capability}` }, 503);
    const cursorRow = this.ctx.storage.sql.exec("SELECT value FROM metadata WHERE key='cursor'").toArray()[0];
    const cursor = Number(cursorRow?.value || 0) % candidates.length;
    const ordered = candidates.slice(cursor).concat(candidates.slice(0, cursor));
    this.ctx.storage.sql.exec("UPDATE metadata SET value=? WHERE key='cursor'", String((cursor + 1) % candidates.length));

    const contentLength = Number(request.headers.get("content-length") || 0);
    if (contentLength > MAX_PROXY_BYTES) return json({ detail: "Request exceeds the free edge gateway 90 MB limit" }, 413);
    let body;
    try {
      if (capability === "voice") {
        const incoming = await request.formData();
        const sample = incoming.get("reference_audio");
        const textValue = String(incoming.get("text") || "").trim();
        const language = String(incoming.get("language") || "ar");
        if (!(sample instanceof File) || !sample.size || sample.size > 30 * 1024 * 1024 || !textValue || textValue.length > 300) {
          return json({ detail: "Invalid voice reference sample or text" }, 400);
        }
        body = new FormData();
        body.append("reference_audio", sample, sample.name || "reference.wav");
        body.append("text", textValue);
        body.append("language_id", language);
      } else {
        body = request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer();
      }
    } catch { return json({ detail: "Could not read request body" }, 400); }
    if (body instanceof ArrayBuffer && body.byteLength > MAX_PROXY_BYTES) return json({ detail: "Request exceeds the free edge gateway 90 MB limit" }, 413);

    for (const worker of ordered) {
      if (!await this.probe(worker)) continue;
      const reservation = this.reserve(worker.name, worker.daily_jobs);
      if (!reservation.reserved) continue;
      const headers = new Headers(request.headers);
      headers.delete("host");
      headers.delete("authorization");
      headers.delete("content-length");
      if (capability === "voice") headers.delete("content-type");
      if (worker.api_key) headers.set("authorization", `Bearer ${worker.api_key}`);
      const targetPath = capability === "voice" ? "/generate" : path;
      const target = new URL(targetPath + new URL(request.url).search, worker.url);
      try {
        const response = await fetch(target, {
          method: request.method, headers, body,
          signal: AbortSignal.timeout(900000), redirect: "manual",
        });
        if (response.ok) {
          const outHeaders = new Headers(response.headers);
          outHeaders.set("x-worker-name", worker.name);
          return new Response(response.body, { status: response.status, headers: outHeaders });
        }
        if (response.status < 500) {
          this.refund(worker.name, reservation.day);
          return response;
        }
        this.refund(worker.name, reservation.day);
      } catch {
        this.refund(worker.name, reservation.day);
      }
    }
    return json({ detail: "All eligible workers failed or exhausted their daily quota" }, 503);
  }

  async generateSong(request) {
    const workers = this.rows("songs");
    if (!workers.length) return json({ detail: "No ACE-Step worker is online" }, 503);
    let form;
    try { form = await request.formData(); } catch { return json({ detail: "Invalid multipart form" }, 400); }
    const prompt = String(form.get("prompt") || "");
    const lyrics = String(form.get("lyrics") || "");
    const genre = String(form.get("genre") || "بوب");
    const mood = String(form.get("mood") || "حزين");
    const language = String(form.get("language") || "مصري");
    const voiceType = String(form.get("voice_type") || "رجل");
    const instrumental = String(form.get("instrumental") || "false") === "true";
    const duration = Number(form.get("duration") || 90);
    if (!Number.isInteger(duration) || duration < 10 || duration > 600) return json({ detail: "Song duration must be 10–600 seconds" }, 400);
    if (!instrumental && !lyrics.trim() && !prompt.trim()) return json({ detail: "Enter a song prompt or lyrics" }, 400);
    const languageCode = language.includes("إنجليزي") ? "en" : "ar";
    const payload = {
      prompt: [prompt.trim(), `Genre: ${genre}`, `Mood: ${mood}`, `Language and dialect: ${language}`,
        instrumental ? "Instrumental only, no vocals" : `Lead singer voice: ${voiceType}`,
        "Full arrangement, coherent intro, verses, chorus and ending."].filter(Boolean).join(", "),
      lyrics: instrumental ? "" : lyrics.trim(), vocal_language: languageCode,
      audio_format: "mp3", audio_duration: duration, thinking: true,
      use_format: false, batch_size: 1, model: "acestep-v15-turbo",
    };
    for (const worker of workers) {
      if (!await this.probe(worker)) continue;
      const reservation = this.reserve(worker.name, worker.daily_jobs);
      if (!reservation.reserved) continue;
      const headers = worker.api_key ? { authorization: `Bearer ${worker.api_key}`, "content-type": "application/json" } : { "content-type": "application/json" };
      try {
        const submitted = await fetch(worker.url + "/release_task", { method: "POST", headers, body: JSON.stringify(payload), signal: AbortSignal.timeout(30000) });
        if (!submitted.ok) { this.refund(worker.name, reservation.day); continue; }
        const taskId = (await submitted.json())?.data?.task_id;
        if (!taskId) { this.refund(worker.name, reservation.day); continue; }
        const deadline = Date.now() + 885000;
        while (Date.now() < deadline) {
          await new Promise((resolve) => setTimeout(resolve, 5000));
          const resultResponse = await fetch(worker.url + "/query_result", {
            method: "POST", headers, body: JSON.stringify({ task_id_list: [taskId] }),
            signal: AbortSignal.timeout(30000),
          });
          if (!resultResponse.ok) throw new Error("ACE-Step query failed");
          const entries = (await resultResponse.json())?.data || [];
          if (!entries.length) continue;
          const entry = entries[0];
          if (entry.status === 2) throw new Error("ACE-Step task failed");
          if (entry.status !== 1) continue;
          let result = entry.result;
          if (typeof result === "string") { try { result = JSON.parse(result); } catch { result = []; } }
          const item = Array.isArray(result) ? result[0] : result;
          if (!item?.file) throw new Error("ACE-Step did not return an audio file");
          const audioUrl = new URL(item.file, worker.url + "/");
          if (audioUrl.origin !== new URL(worker.url).origin) throw new Error("Unsafe ACE-Step audio URL");
          const audio = await fetch(audioUrl, { headers: worker.api_key ? { authorization: `Bearer ${worker.api_key}` } : {}, signal: AbortSignal.timeout(60000) });
          if (!audio.ok || !audio.headers.get("content-type")?.startsWith("audio/")) throw new Error("Invalid audio response");
          return new Response(audio.body, { status: 200, headers: { "content-type": "audio/mpeg", "content-disposition": 'attachment; filename="ai-song.mp3"', "x-audio-engine": "ACE-Step-1.5", "x-worker-name": worker.name } });
        }
        throw new Error("ACE-Step generation timed out");
      } catch {
        this.refund(worker.name, reservation.day);
      }
    }
    return json({ detail: "ACE-Step workers are unavailable or generation failed" }, 503);
  }
}
