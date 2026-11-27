"use strict";
const readline = require("readline");
const mineflayer = require("mineflayer");
const bots = new Map();
const desired = new Map();
const states = new Map();
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function send(id, ok, result, error) {
  process.stdout.write(JSON.stringify({ id, ok, result, error }) + "\n");
}
function setState(slot, state, detail) {
  const cfg = desired.get(slot) || {};
  states.set(slot, { slot, username: cfg.username || `XZY-AFK-${slot}`, state, host: cfg.host || null, port: cfg.port || null, detail: String(detail || "") });
}
function stopControls(bot) {
  try { for (const c of ["forward","back","left","right","jump","sprint","sneak"]) bot.setControlState(c, false); } catch (_) {}
}
async function movementLoop(bot, slot) {
  // Keep issuing ordinary movement inputs so the bot does not remain idle.
  const directions = ["forward", "back", "left", "right"];
  while (desired.has(slot) && bots.get(slot) === bot && bot.entity) {
    const chosen = directions[Math.floor(Math.random() * directions.length)];
    for (const d of directions) {
      try { bot.setControlState(d, d === chosen); } catch (_) {}
    }
    try { bot.setControlState("sprint", chosen === "forward" && Math.random() < 0.35); } catch (_) {}
    try { bot.setControlState("jump", Math.random() < 0.45); } catch (_) {}
    await sleep(3500 + Math.floor(Math.random() * 1500));
    try { bot.setControlState("jump", false); } catch (_) {}
  }
  stopControls(bot);
}
function waitForSpawn(bot, timeoutMs) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const finish = (err) => {
      if (settled) return; settled = true; clearTimeout(timer);
      bot.removeListener("spawn", onSpawn);
      bot.removeListener("error", onError);
      bot.removeListener("kicked", onKicked);
      bot.removeListener("end", onEnd);
      err ? reject(err) : resolve();
    };
    const onSpawn = () => finish();
    const onError = err => finish(new Error(err?.message || String(err)));
    const onKicked = reason => finish(new Error(`Kicked: ${JSON.stringify(reason)}`));
    const onEnd = reason => finish(new Error(`Disconnected before spawn: ${reason || "connection closed"}`));
    const timer = setTimeout(() => finish(new Error("Timed out waiting for server; will retry.")), timeoutMs);
    bot.once("spawn", onSpawn); bot.once("error", onError); bot.once("kicked", onKicked); bot.once("end", onEnd);
  });
}
function waitForDisconnect(bot) {
  return new Promise(resolve => {
    let done = false;
    const finish = reason => {
      if (done) return; done = true;
      bot.removeListener("end", onEnd); bot.removeListener("kicked", onKicked); bot.removeListener("error", onError);
      resolve(reason || "Disconnected");
    };
    const onEnd = reason => finish(reason || "Disconnected");
    const onKicked = reason => finish(`Kicked: ${JSON.stringify(reason)}`);
    const onError = err => finish(`Network error: ${err?.message || err}`);
    bot.once("end", onEnd); bot.once("kicked", onKicked); bot.once("error", onError);
  });
}
async function runConnectionLoop(slot) {
  let delay = 5000;
  while (desired.has(slot)) {
    const cfg = desired.get(slot);
    setState(slot, "connecting", `Trying ${cfg.host}:${cfg.port}`);
    let bot;
    try {
      bot = mineflayer.createBot({
        host: cfg.host, port: Number(cfg.port), username: cfg.username,
        auth: "offline", version: "26.2", hideErrors: false,
      });
      bots.set(slot, bot);
      await waitForSpawn(bot, 60000);
      if (!desired.has(slot)) { try { bot.quit("Stopped"); } catch (_) {} break; }
      delay = 5000;
      setState(slot, "connected", `Online at ${cfg.host}:${cfg.port}; continuous AFK movement active.`);
      const mover = movementLoop(bot, slot);
      const reason = await waitForDisconnect(bot);
      stopControls(bot);
      await Promise.race([mover, sleep(1000)]);
      if (bots.get(slot) === bot) bots.delete(slot);
      if (!desired.has(slot)) break;
      setState(slot, "reconnecting", `${reason}. Rejoining in ${Math.round(delay/1000)} seconds.`);
    } catch (err) {
      if (bot) {
        stopControls(bot);
        try { bot.quit("Retrying connection"); } catch (_) {}
        if (bots.get(slot) === bot) bots.delete(slot);
      }
      if (!desired.has(slot)) break;
      setState(slot, "reconnecting", `${err?.message || err}. Retrying in ${Math.round(delay/1000)} seconds.`);
    }
    await sleep(delay);
    delay = Math.min(5000, Math.round(delay * 1.5));
  }
  if (!desired.has(slot)) setState(slot, "offline", "Stopped by Discord admin.");
}
async function connect(req) {
  const slot = Number(req.slot);
  if (!Number.isInteger(slot) || slot < 1 || slot > 5) throw new Error("Slot must be 1 to 5.");
  if (desired.has(slot)) return { detail: `Already scheduled for ${desired.get(slot).host}:${desired.get(slot).port}. Use /leave first to change server.` };
  const username = String(req.username || `XZY-AFK-${slot}`).replace(/[^A-Za-z0-9_]/g, "_").slice(0,16);
  desired.set(slot, { host:req.host, port:Number(req.port), username });
  setState(slot, "connecting", "Connection manager started; retrying until connected or /leave is used.");
  runConnectionLoop(slot).catch(err => setState(slot, "error", err?.message || err));
  return { detail: `Connection manager started for ${username}. It will keep retrying every 5 seconds (maximum) until the server accepts it or /leave is used.` };
}
async function disconnect(req) {
  const slot=Number(req.slot); desired.delete(slot);
  const bot=bots.get(slot);
  if (bot) { stopControls(bot); try { bot.quit("Stopped by Discord admin"); } catch (_) {} bots.delete(slot); }
  setState(slot,"offline","Stopped by Discord admin; auto-reconnect disabled.");
  return { detail: bot ? "Disconnected and reconnect disabled." : "Reconnect disabled; bot already offline." };
}
async function status() { return Array.from({length:5},(_,i)=>states.get(i+1)||({slot:i+1,username:`XZY-AFK-${i+1}`,state:"offline",detail:"Not started"})); }
async function handle(req) {
  switch(req.action) {
    case "connect": return connect(req);
    case "disconnect": return disconnect(req);
    case "status": return status();
    default: throw new Error("Unknown runtime request");
  }
}
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
rl.on("line",async line=>{let req;try{req=JSON.parse(line);const result=await handle(req);send(req.id,true,result);}catch(err){send(req&&req.id,false,null,String(err&&err.message||err));}});
