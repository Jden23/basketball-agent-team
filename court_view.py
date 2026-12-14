"""Turn the game into an animated basketball court (HTML + JavaScript).

Python works out every move first. The browser then plays the moves back:
the players glide to new spots, the ball flies (arcs on shots), and the
score and play-by-play update.
"""

import json
import random

COURT_W, COURT_H = 600, 320

# Where each player stands on its own side. Red attacks the right basket, Blue the left.
SPOTS = {
    "Red": {"PG": (110, 160), "SG": (180, 60), "SF": (180, 260), "PF": (240, 110), "C": (240, 210)},
    "Blue": {"PG": (490, 160), "SG": (420, 60), "SF": (420, 260), "PF": (360, 110), "C": (360, 210)},
}
BASKETS = {"Red": (572, 160), "Blue": (28, 160)}


def build_frames(raw: list[dict], final_text: str | None = None) -> list[dict]:
    """Turn the raw game events into animation steps with exact player and ball positions."""
    rng = random.Random(1)
    frames = []
    for item in raw:
        if item["type"] == "tip":
            frames.append({"type": "tip", "text": item["text"]})
            continue

        team, holder, action, result = item["team"], item["holder"], item["action"], item["result"]
        post_team, post_holder = item["post_team"], item["post_holder"]

        # every player moves a little each turn, so the court looks alive
        players = {
            t: {pos: [x + rng.uniform(-10, 10), y + rng.uniform(-10, 10)] for pos, (x, y) in SPOTS[t].items()}
            for t in SPOTS
        }
        # a drive moves the holder toward the basket
        if action == "drive":
            x, y = players[team][holder]
            step = 60 if BASKETS[team][0] > x else -60
            players[team][holder] = [x + step, y]

        bx, by = BASKETS[team]
        if action == "shoot":
            if "scored" in result:
                kind, end = "made", [bx, by]
            else:
                kind = "miss"
                side = -25 if bx > 300 else 25
                end = [bx + side + rng.uniform(-8, 8), by + rng.uniform(-60, 60)]
        else:
            kind = "pass"
            end = players[post_team][post_holder]

        frames.append({
            "type": "move",
            "team": team,
            "players": players,
            "ball_end": end,
            "kind": kind,
            "owner": [post_team, post_holder],
            "text": result,
            "log": f"Q{item['quarter']} {team} {holder} -> {action}: {result}",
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
    <circle cx="28" cy="160" r="9" fill="none" stroke="#ff7043" stroke-width="3"/>
    <circle cx="572" cy="160" r="9" fill="none" stroke="#ff7043" stroke-width="3"/>
    <g id="players"></g>
    <circle id="ball" cx="300" cy="160" r="8" fill="#ffb300" stroke="black" stroke-width="1.5"/>
    <text id="flash" x="300" y="48" text-anchor="middle" font-size="30" font-weight="bold"
          fill="#fff59d" stroke="black" stroke-width="1"></text>
  </svg>
  <div id="side">
    <div id="score">Red <span id="red">0</span> - <span id="blue">0</span> Blue</div>
    <div id="quarter">Get ready...</div>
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
const layer = document.getElementById("players");
const circles = {};

for (const t of ["Red", "Blue"]) {
  for (const p of ["PG", "SG", "SF", "PF", "C"]) {
    const c = document.createElementNS(SVGNS, "circle");
    c.setAttribute("r", 20); c.setAttribute("fill", COLORS[t]);
    c.setAttribute("stroke", "white"); c.setAttribute("stroke-width", 2);
    const tx = document.createElementNS(SVGNS, "text");
    tx.setAttribute("text-anchor", "middle"); tx.setAttribute("font-size", 13);
    tx.setAttribute("font-weight", "bold"); tx.setAttribute("fill", "white");
    tx.textContent = p;
    layer.appendChild(c); layer.appendChild(tx);
    circles[t + p] = {c: c, tx: tx};
  }
}

const ball = document.getElementById("ball");
const flash = document.getElementById("flash");
const logBox = document.getElementById("log");
let pos = JSON.parse(JSON.stringify(START));
let ballPos = [300, 160];

function setPlayer(t, p, x, y) {
  const e = circles[t + p];
  e.c.setAttribute("cx", x); e.c.setAttribute("cy", y);
  e.tx.setAttribute("x", x); e.tx.setAttribute("y", y + 5);
}
function drawPlayers(pl) {
  for (const t in pl) for (const p in pl[t]) setPlayer(t, p, pl[t][p][0], pl[t][p][1]);
}
function setBall(x, y) { ball.setAttribute("cx", x); ball.setAttribute("cy", y); }
function highlight(owner) {
  for (const k in circles) {
    const on = owner && k === owner[0] + owner[1];
    circles[k].c.setAttribute("stroke", on ? "yellow" : "white");
    circles[k].c.setAttribute("stroke-width", on ? 5 : 2);
  }
}
function ease(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
function addLog(text) {
  logBox.textContent += text + "\\n";
  logBox.scrollTop = logBox.scrollHeight;
}

drawPlayers(pos);
setBall(300, 160);

function animate(f, done) {
  const from = JSON.parse(JSON.stringify(pos));
  const b0 = ballPos.slice();
  const b1 = f.ball_end;
  const dur = 1000;
  const t0 = performance.now();
  function frame(now) {
    const raw = Math.min(1, (now - t0) / dur);
    const e = ease(raw);
    for (const t in f.players) {
      for (const p in f.players[t]) {
        const a = from[t][p], b = f.players[t][p];
        setPlayer(t, p, a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e);
      }
    }
    const x = b0[0] + (b1[0] - b0[0]) * raw;
    let y = b0[1] + (b1[1] - b0[1]) * raw;
    if (f.kind === "made" || f.kind === "miss") y -= Math.sin(Math.PI * raw) * 110;
    setBall(x, y);
    if (raw < 1) {
      requestAnimationFrame(frame);
    } else {
      pos = f.players;
      ballPos = b1.slice();
      setBall(b1[0], b1[1]);
      done();
    }
  }
  requestAnimationFrame(frame);
}

function showResult(f) {
  let s = "";
  if (f.kind === "made") s = "+2 POINTS!";
  else if (f.kind === "miss") s = "MISSED";
  else if (f.text.indexOf("Turnover") !== -1) s = "TURNOVER";
  flash.textContent = s;
}

function fastForward(n) {
  // show the moves that already happened instantly, without animation
  let last = null;
  for (let i = 0; i < n && i < FRAMES.length; i++) {
    const f = FRAMES[i];
    if (f.type === "tip") { addLog(f.text); continue; }
    addLog(f.log);
    pos = f.players;
    ballPos = f.ball_end.slice();
    last = f;
  }
  if (last) {
    drawPlayers(pos);
    setBall(ballPos[0], ballPos[1]);
    document.getElementById("red").textContent = last.score.Red;
    document.getElementById("blue").textContent = last.score.Blue;
    document.getElementById("quarter").textContent = "Quarter " + last.quarter;
    highlight(last.owner);
  }
  return n;
}

let idx = fastForward(START_AT);
function nextFrame() {
  if (idx >= FRAMES.length) return;
  const f = FRAMES[idx++];
  if (f.type === "tip") {
    addLog(f.text);
    setTimeout(nextFrame, 700);
    return;
  }
  document.getElementById("quarter").textContent = "Quarter " + f.quarter;
  addLog(f.log);
  highlight(null);
  animate(f, function () {
    showResult(f);
    document.getElementById("red").textContent = f.score.Red;
    document.getElementById("blue").textContent = f.score.Blue;
    highlight(f.owner);
    setTimeout(nextFrame, 600);
  });
}
nextFrame();
</script>
</body></html>
"""


def build_page(frames: list[dict], start_at: int = 0) -> str:
    """Put the frames into the HTML page. start_at = how many frames were already shown."""
    return TEMPLATE.replace("__FRAMES__", json.dumps(frames)).replace("__START__", str(start_at))
