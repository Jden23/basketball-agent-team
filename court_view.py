"""Turn the game into an animated basketball court (HTML + JavaScript).

Python works out every move with the real game rules. The browser then
animates them: players run to new spots, the ball dribbles, arcs on shots,
bounces off the rim on misses, and drops through the net on baskets.
"""

import json
import random

COURT_W, COURT_H = 600, 320

# Where each player starts on its own side. Red attacks the right basket, Blue the left.
SPOTS = {
    "Red": {"PG": (110, 160), "SG": (180, 60), "SF": (180, 260), "PF": (240, 110), "C": (240, 210)},
    "Blue": {"PG": (490, 160), "SG": (420, 60), "SF": (420, 260), "PF": (360, 110), "C": (360, 210)},
}
BASKETS = {"Red": (572, 160), "Blue": (28, 160)}


# Court places a player can move to. Written for Red attacking the right basket;
# Blue's spots are mirrored (x -> 600 - x).
ZONES = {
    "paint": (500, 160), "high_post": (450, 130), "top_key": (440, 95), "bottom_key": (440, 225),
    "left_wing": (380, 45), "right_wing": (380, 275), "corner_top": (525, 35), "corner_bottom": (525, 285),
}


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _zone_point(team: str, zone: str, rng: random.Random) -> list[float]:
    x, y = ZONES[zone]
    if team == "Blue":
        x = COURT_W - x
    return [_clamp(x + rng.uniform(-12, 12), 30, 570), _clamp(y + rng.uniform(-12, 12), 25, 295)]


def build_frames(raw: list[dict], final_text: str | None = None) -> list[dict]:
    """Turn the raw game events into animation steps with player and ball positions.

    - The ball holder moves to the zone the AI (or the rules) picked.
    - Teammates spread out into other zones.
    - Defenders stand between the ball and the basket they guard.
    """
    rng = random.Random(1)
    frames = []
    for item in raw:
        if item["type"] == "tip":
            frames.append({"type": "tip", "text": item["text"]})
            continue

        team, holder, action, result = item["team"], item["holder"], item["action"], item["result"]
        post_team, post_holder = item["post_team"], item["post_holder"]
        source = item.get("source", "rules")
        defense = "Blue" if team == "Red" else "Red"

        # attackers: the holder goes to its zone (a drive goes into the paint), teammates spread out
        holder_zone = "paint" if action == "drive" else item.get("zone", "top_key")
        other_zones = [z for z in ZONES if z != holder_zone]
        rng.shuffle(other_zones)
        players = {t: {} for t in SPOTS}
        players[team][holder] = _zone_point(team, holder_zone, rng)
        mates = [p for p in SPOTS[team] if p != holder]
        for mate, zone in zip(mates, other_zones):
            players[team][mate] = _zone_point(team, zone, rng)

        # man-to-man: each defender guards the attacker in the same position,
        # standing a bit between that attacker and the basket they shoot at
        dx, dy = BASKETS[defense]  # the defenders guard their own basket
        for p in SPOTS[defense]:
            ax, ay = players[team][p]
            frac = rng.uniform(0.12, 0.2)  # close guarding: right next to the attacker
            x = ax + (dx - ax) * frac + rng.uniform(-8, 8)
            y = ay + (dy - ay) * frac + rng.uniform(-8, 8)
            players[defense][p] = [_clamp(x, 40, 560), _clamp(y, 25, 295)]

        # where the ball ends up (shots go at the basket this team attacks)
        hx, hy = BASKETS[team]
        block_at = None
        if action == "shoot":
            if "scored" in result:
                kind, end = "made", [hx, hy]
            elif "BLOCKED" in result:
                # the defender closest to the shot line jumps into the ball's path
                sx, sy = players[team][holder]
                mx, my = (sx + hx) / 2, (sy + hy) / 2
                blocker = min(SPOTS[defense], key=lambda p: (players[defense][p][0] - mx) ** 2 + (players[defense][p][1] - my) ** 2)
                block_at = [sx + (hx - sx) * 0.6, sy + (hy - sy) * 0.6]
                players[defense][blocker] = list(block_at)
                kind = "block"
                end = players[post_team][post_holder]  # the ball bounces to the defense
            else:
                kind = "miss"
                end = players[post_team][post_holder]  # the defender who gets the rebound
        else:
            kind = "pass"
            end = players[post_team][post_holder]

        frames.append({
            "type": "move",
            "team": team,
            "action": action,
            "players": players,
            "ball_end": end,
            "kind": kind,
            "block_at": block_at,
            "owner": [post_team, post_holder],
            "text": result,
            "source": source,
            "log": f"Q{item['quarter']} {team} {holder} ({source}) -> {action}: {result}",
            "score": item["score"],
            "quarter": item["quarter"],
        })

    if final_text is not None:
        frames.append({"type": "tip", "text": final_text})
    return frames


TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  body { font-family: sans-serif; margin: 0; }
  #wrap { display: flex; gap: 16px; flex-wrap: wrap; align-items: flex-start; }
  #court { width: 100%; max-width: 620px; }
  #side { flex: 1; min-width: 220px; }
  #score { font-size: 26px; font-weight: bold; }
  #quarter { color: #555; margin-bottom: 6px; }
  #log { height: 300px; overflow-y: auto; background: #f5f5f5; border-radius: 8px;
         padding: 8px; font-family: monospace; font-size: 12px; white-space: pre-wrap; }
</style></head>
<body>
<div id="wrap">
  <svg id="court" viewBox="0 0 600 320" xmlns="http://www.w3.org/2000/svg"
       style="background:#d98c3f; border-radius:12px">
    <rect x="6" y="6" width="588" height="308" fill="none" stroke="white" stroke-width="3"/>
    <line x1="300" y1="6" x2="300" y2="314" stroke="white" stroke-width="3"/>
    <circle cx="300" cy="160" r="45" fill="none" stroke="white" stroke-width="3"/>
    <rect x="6" y="105" width="95" height="110" fill="none" stroke="white" stroke-width="3"/>
    <rect x="499" y="105" width="95" height="110" fill="none" stroke="white" stroke-width="3"/>
    <!-- backboards -->
    <rect x="8" y="140" width="6" height="40" fill="#eceff1" stroke="#555"/>
    <rect x="586" y="140" width="6" height="40" fill="#eceff1" stroke="#555"/>
    <!-- hoops with net -->
    <circle cx="28" cy="160" r="10" fill="none" stroke="#ff7043" stroke-width="3"/>
    <circle cx="572" cy="160" r="10" fill="none" stroke="#ff7043" stroke-width="3"/>
    <circle cx="28" cy="160" r="5" fill="none" stroke="white" stroke-width="1" stroke-dasharray="2 2"/>
    <circle cx="572" cy="160" r="5" fill="none" stroke="white" stroke-width="1" stroke-dasharray="2 2"/>
    <g id="players"></g>
    <ellipse id="shadow" cx="300" cy="160" rx="7" ry="3.5" fill="black" opacity="0.35"/>
    <circle id="ball" cx="300" cy="160" r="8" fill="#ff8f00" stroke="black" stroke-width="1.5"/>
    <rect id="bannerbg" x="70" y="128" width="460" height="64" rx="12" fill="black" opacity="0"/>
    <text id="banner" x="300" y="172" text-anchor="middle" font-size="36" font-weight="bold"
          fill="#ffeb3b" opacity="0"></text>
    <text id="flash" x="300" y="46" text-anchor="middle" font-size="30" font-weight="bold"
          fill="#fff59d" stroke="black" stroke-width="1"></text>
  </svg>
  <div id="side">
    <div id="score">Red <span id="red">0</span> - <span id="blue">0</span> Blue</div>
    <div id="quarter">Get ready...</div>
    <div id="source" style="font-weight:bold; margin-bottom:6px;"></div>
    <div id="log"></div>
  </div>
</div>
<script>
const FRAMES = __FRAMES__;
const START_AT = __START__;
const SVGNS = "http://www.w3.org/2000/svg";
const COLORS = {Red: "#e53935", Blue: "#1e88e5"};
const START = {Red: {PG: [110,160], SG: [180,60], SF: [180,260], PF: [240,110], C: [240,210]},
               Blue: {PG: [490,160], SG: [420,60], SF: [420,260], PF: [360,110], C: [360,210]}};
const HOOP = {Red: [572,160], Blue: [28,160]};
const layer = document.getElementById("players");
const ballEl = document.getElementById("ball");
const shadowEl = document.getElementById("shadow");
const flash = document.getElementById("flash");
const logBox = document.getElementById("log");

// build the 10 players
const P = {};
for (const t of ["Red", "Blue"]) {
  for (const p of ["PG", "SG", "SF", "PF", "C"]) {
    const g = document.createElementNS(SVGNS, "g");
    const c = document.createElementNS(SVGNS, "circle");
    c.setAttribute("r", 20); c.setAttribute("fill", COLORS[t]);
    c.setAttribute("stroke", "white"); c.setAttribute("stroke-width", 2);
    const tx = document.createElementNS(SVGNS, "text");
    tx.setAttribute("text-anchor", "middle"); tx.setAttribute("font-size", 12);
    tx.setAttribute("font-weight", "bold"); tx.setAttribute("fill", "white");
    tx.textContent = p;
    g.appendChild(c); g.appendChild(tx); layer.appendChild(g);
    P[t + p] = {team: t, pos: p, x: START[t][p][0], y: START[t][p][1], c: c, tx: tx,
                phase: Math.random() * 6.28,
                homeX: START[t][p][0], homeY: START[t][p][1], tgtX: START[t][p][0], tgtY: START[t][p][1], nextT: 0};
  }
}

// the ball: ground position (x,y) and height z above the ground
const ball = {x: 300, y: 160, z: 0, owner: null, anim: null};

function ease(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
function addLog(text) {
  logBox.textContent += text + "\\n";
  logBox.scrollTop = logBox.scrollHeight;
}
function highlight(owner) {
  for (const k in P) {
    const on = owner && k === owner[0] + owner[1];
    P[k].c.setAttribute("stroke", on ? "yellow" : "white");
    P[k].c.setAttribute("stroke-width", on ? 5 : 2);
  }
}

// the moves of the current animation
let anim = null;
let pendingNext = null;

function startMove(f, done) {
  const from = {};
  const to = {};
  for (const k in P) from[k] = {x: P[k].x, y: P[k].y};
  for (const t in f.players) for (const p in f.players[t]) to[t + p] = f.players[t][p];
  const d = Math.hypot(f.ball_end[0] - ball.x, f.ball_end[1] - ball.y);
  // slower and easier to follow: a pass takes about a second, a shot or rebound a bit longer
  const dur = f.kind === "made" ? 1600
            : (f.kind === "miss" || f.kind === "block") ? 1300
            : Math.max(1100, Math.min(3000, 1000 + d * 2));
  anim = {f: f, from: from, to: to, t0: performance.now(), dur: dur,
          ballFrom: {x: ball.x, y: ball.y}, done: done};
  ball.owner = null;
}

function ballPosition(a, u) {
  // returns {x, y, z, alpha} for the ball at progress u (0..1)
  const f = a.f;
  const from = a.ballFrom, to = {x: f.ball_end[0], y: f.ball_end[1]};
  if (f.kind === "block") {
    const c = {x: f.block_at[0], y: f.block_at[1]};
    if (u < 0.4) {                                          // the shot flies into the defender
      const v = u / 0.4;
      return {x: from.x + (c.x - from.x) * v, y: from.y + (c.y - from.y) * v,
              z: 40 * Math.sin(Math.PI * v), alpha: 1};
    }
    const v = (u - 0.4) / 0.6;                              // deflected back to the defense
    return {x: c.x + (to.x - c.x) * v, y: c.y + (to.y - c.y) * v,
            z: 18 * Math.abs(Math.sin(v * Math.PI * 1.5)) * (1 - v), alpha: 1};
  }
  if (f.kind === "made") {
    const x = from.x + (to.x - from.x) * u;
    const y = from.y + (to.y - from.y) * u;
    const z = 90 * Math.sin(Math.PI * Math.min(u, 0.92));
    const alpha = u > 0.92 ? 1 - (u - 0.92) / 0.08 : 1;     // drops through the net
    return {x: x, y: y, z: z, alpha: alpha};
  }
  if (f.kind === "miss") {
    const rim = {x: HOOP[f.team][0] + (HOOP[f.team][0] > 300 ? -22 : 22), y: HOOP[f.team][1]};
    if (u < 0.45) {                                         // flight to the rim
      const v = u / 0.45;
      return {x: from.x + (rim.x - from.x) * v, y: from.y + (rim.y - from.y) * v,
              z: 70 * Math.sin(Math.PI * v), alpha: 1};
    }
    const v = (u - 0.45) / 0.55;                            // one quick bounce, then to the rebounder
    return {x: rim.x + (to.x - rim.x) * v, y: rim.y + (to.y - rim.y) * v,
            z: 22 * Math.abs(Math.sin(v * Math.PI * 1.5)) * (1 - v), alpha: 1};
  }
  // pass or drive or turnover: a straight line, with a dribble bounce on a drive
  const x = from.x + (to.x - from.x) * u;
  const y = from.y + (to.y - from.y) * u;
  const dist = Math.hypot(to.x - from.x, to.y - from.y);
  let z = Math.min(35, dist / 7) * Math.sin(Math.PI * u);
  if (f.action === "drive") z = 16 * Math.abs(Math.sin(u * Math.PI * 3));
  return {x: x, y: y, z: z, alpha: 1};
}

function finishMove(a) {
  const f = a.f;
  ball.x = f.ball_end[0]; ball.y = f.ball_end[1]; ball.z = 0;
  ball.owner = f.owner;
  anim = null;
  for (const k in P) { P[k].homeX = P[k].x; P[k].homeY = P[k].y; }
  showResult(f);
  document.getElementById("red").textContent = f.score.Red;
  document.getElementById("blue").textContent = f.score.Blue;
  highlight(f.owner);
  a.done();
}

// the big banner: GAME ON!, QUARTER 2, FULL TIME, ...
const bannerEl = document.getElementById("banner");
const bannerBg = document.getElementById("bannerbg");
let bannerTimer = null;
function hideBanner() {
  clearTimeout(bannerTimer);
  bannerEl.setAttribute("opacity", 0);
  bannerBg.setAttribute("opacity", 0);
}
// ms = 0 means the banner stays until someone clicks it (used for GAME OVER)
function showBanner(text, ms) {
  if (ms === undefined) ms = 2200;
  bannerEl.textContent = text;
  bannerEl.setAttribute("opacity", 1);
  bannerBg.setAttribute("opacity", 0.75);
  clearTimeout(bannerTimer);
  if (ms > 0) bannerTimer = setTimeout(hideBanner, ms);
}
bannerEl.addEventListener("click", hideBanner);
bannerBg.addEventListener("click", hideBanner);
bannerEl.style.cursor = "pointer";
bannerBg.style.cursor = "pointer";

function showResult(f) {
  let s = "";
  if (f.kind === "made") s = "+2 POINTS!";
  else if (f.kind === "block") s = "BLOCKED!";
  else if (f.kind === "miss") s = "MISSED";
  else if (f.text.indexOf("Turnover") !== -1) s = "TURNOVER";
  flash.textContent = s;
}

let lastNow = 0;
// one loop draws everything: idle movement, the dribble, and animations
function tick(now) {
  if (anim) {
    const u = Math.min(1, (now - anim.t0) / anim.dur);
    const e = ease(u);
    for (const k in anim.to) {
      const a = anim.from[k], b = anim.to[k];
      P[k].x = a.x + (b[0] - a.x) * e;
      P[k].y = a.y + (b[1] - a.y) * e;
    }
    const bp = ballPosition(anim, u);
    ball.x = bp.x; ball.y = bp.y; ball.z = bp.z;
    ballEl.setAttribute("opacity", bp.alpha);
    if (u >= 1) finishMove(anim);
  } else if (ball.owner) {
    // the ball dribbles under the player who has it
    const o = P[ball.owner[0] + ball.owner[1]];
    ball.x = o.x + (o.team === "Red" ? 22 : -22); ball.y = o.y;
    ball.z = 14 * Math.abs(Math.sin(now / 260));
    ballEl.setAttribute("opacity", 1);
  }

  // between moves, every player keeps running around its spot, like real players
  const dt = lastNow ? Math.min(0.05, (now - lastNow) / 1000) : 0;
  lastNow = now;
  if (!anim) {
    for (const k in P) {
      const p = P[k];
      if (now > p.nextT) {
        p.tgtX = Math.max(30, Math.min(570, p.homeX + Math.random() * 110 - 55));
        p.tgtY = Math.max(25, Math.min(295, p.homeY + Math.random() * 110 - 55));
        p.nextT = now + 600 + Math.random() * 1200;
      }
      const dx = p.tgtX - p.x, dy = p.tgtY - p.y;
      const dist = Math.hypot(dx, dy);
      const step = Math.min(dist, 95 * dt);                 // running speed
      if (dist > 0) { p.x += dx / dist * step; p.y += dy / dist * step; }
    }
  }
  // small wobble on top, so nobody looks frozen
  for (const k in P) {
    const p = P[k];
    const wx = 4 * Math.sin(now / 420 + p.phase);
    const wy = 4 * Math.cos(now / 610 + p.phase);
    p.c.setAttribute("cx", p.x + wx); p.c.setAttribute("cy", p.y + wy);
    p.tx.setAttribute("x", p.x + wx); p.tx.setAttribute("y", p.y + wy + 4);
  }

  // top-down view: the ball stays on the court. Higher = bigger, so it looks like it is in the air.
  ballEl.setAttribute("cx", ball.x); ballEl.setAttribute("cy", ball.y);
  ballEl.setAttribute("r", 8 + ball.z / 10);
  shadowEl.setAttribute("opacity", 0);
  requestAnimationFrame(tick);
}

function fastForward(n) {
  // show the moves that already happened instantly, without animation
  let last = null;
  for (let i = 0; i < n && i < FRAMES.length; i++) {
    const f = FRAMES[i];
    if (f.type === "tip") { addLog(f.text); continue; }
    addLog(f.log);
    for (const t in f.players) for (const p in f.players[t]) {
      P[t + p].x = f.players[t][p][0]; P[t + p].y = f.players[t][p][1];
    }
    ball.x = f.ball_end[0]; ball.y = f.ball_end[1]; ball.z = 0;
    ball.owner = f.owner;
    last = f;
    for (const t in f.players) for (const p in f.players[t]) {
      P[t + p].homeX = P[t + p].x; P[t + p].homeY = P[t + p].y;
    }
  }
  if (last) {
    document.getElementById("red").textContent = last.score.Red;
    document.getElementById("blue").textContent = last.score.Blue;
    document.getElementById("quarter").textContent = "Quarter " + last.quarter;
    highlight(last.owner);
  }
  return n;
}

let idx = fastForward(START_AT);
let lastQuarter = idx > 0 ? FRAMES[idx - 1].quarter || 1 : 0;
function nextFrame() {
  if (idx >= FRAMES.length) {
    setTimeout(nextFrame, 400);   // wait for the next move (live game)
    return;
  }
  const f = FRAMES[idx++];
  if (f.type === "tip") {
    if (f.text.indexOf("Final score") === 0) showBanner("GAME OVER", 0);  // stays until clicked
    addLog(f.text);
    setTimeout(nextFrame, 800);
    return;
  }
  if (f.quarter !== lastQuarter) {
    if (lastQuarter === 0 && START_AT === 0) showBanner("GAME ON!");
    else if (f.quarter !== lastQuarter) showBanner("QUARTER " + f.quarter);
    lastQuarter = f.quarter;
  }
  document.getElementById("quarter").textContent = "Quarter " + f.quarter;
  document.getElementById("source").textContent = "Decided by: " + f.source;
  addLog(f.log);
  highlight(null);
  // the player who gets the ball holds it (dribbling) for about 3 seconds before the next move
  startMove(f, function () { setTimeout(nextFrame, 3000); });
}
requestAnimationFrame(tick);
nextFrame();
</script>
</body></html>
"""


def build_page(frames: list[dict], start_at: int = 0) -> str:
    """Put the frames into the HTML page. start_at = how many frames were already shown."""
    return TEMPLATE.replace("__FRAMES__", json.dumps(frames)).replace("__START__", str(start_at))
