/** Engraved lines on an elastic skin. The cursor pushes the skin up, and it answers as a drumhead does: a crest ahead of a fast stroke, a
 *  wake that rings out behind it, a ring where it is tapped. The waves of the banknote are the skin's contour lines, so they close into
 *  rings round the cursor. Other lines (a rosette, the ribbons on a card) are pushed aside by its slope.
 *  The lines that bend round the cursor are inspired by CorgiMix's digitalhealthnow.app. The code is our own. */
import { handOn, inSteps, type Hand } from "./steps.ts";

export type Ink = readonly [r: number, g: number, b: number, alpha: number];
export type Line = {
  /** Where it runs, 3 to 5 px from point to point, how thick it is there, and its ink there if that isn't the line's own. */
  points: [x: number, y: number, width: number, ink?: Ink][];
  ink: Ink;
  /** How far the skin pushes it, and how much it wanders by itself, from 0 to 1. */
  bend: number;
  drift: number;
  when?: When;
};
/** On a foil: at which turn it is seen best, from -1 to 1, and how far from there it has gone. Without it, it is always there. */
export type When = readonly [turn: number, reach: number];
/** A family of waves over the whole field, `every` px apart. Each sway is [height, length along, length across, speed]. */
export type Waves = { every: number; width: number; ink: Ink; tilt: number; sways: [Sway, Sway, Sway] };
/** Other waves that come up as the foil turns. */
export type Turned = { waves: [Waves, Waves]; when: When };
type Sway = readonly [height: number, along: number, across: number, speed: number];
/** Where small print stands: the lines get paler by `strength`, and nothing shows where that begins. */
export type Calm = { x: number; y: number; width: number; height: number; strength: number };
/** `mouth` is where a voice comes out of the field. */
export type FieldLook = {
  lines: Line[]; waves?: [Waves, Waves]; mouth?: readonly [x: number, y: number]; width: number; height: number;
  /** The waves by the turn, in place of `waves`; the foil's four colours, and how far the inks run into them; and how much the lines catch the light. */
  turned?: Turned[]; hues?: readonly (readonly [number, number, number])[]; foil?: number; gleam?: number;
};

export const CELL = 5; // The skin is worked out every 5 px.
const FAST = 250; // How fast a wave runs, in px a second. A quicker stroke has its crest ahead of it.
const STIFF = 230; // Pulls the skin back at once, so that nothing moves far from the cursor.
const LOSS = 3.4;
const TIP = 11; // The radius of the push, in px.
const PUSH = 25000;

const SKIN = `#version 300 es
precision highp float; precision highp sampler2D;
uniform sampler2D skin; uniform vec2 size, cells, shine; uniform float dots, time, turn; uniform vec3 hues[4]; // shine: foil, gleam
float seen(vec2 when, vec2 p) { return when.y > 0. ? 1. - smoothstep(0., 1., abs(turn + (p.x / size.x - .5) * .5 - when.x) / when.y) : 1.; }
vec3 lit(vec3 ink, vec2 p) { // The foil's colours run along with the turn, and a band of light crosses it.
  vec2 q = p / size; float t = fract(q.x * .7 + q.y * .45 + turn * .8) * 4.; int i = int(t);
  float band = (q.x - .5 + (q.y - .5) * .45 - turn * .75 - .22) / .13;
  return mix(mix(ink, mix(hues[i & 3], hues[(i + 1) & 3], smoothstep(0., 1., t - float(i))), shine.x), vec3(1., .95, .8), shine.y * exp(-band * band));
}
float up(vec2 cell) { return textureLod(skin, (cell + .5) / cells, 0.).r; }`;
const LINE_VERTEX = `${SKIN}
layout(location=0) in vec4 at; // place and direction
layout(location=1) in vec4 how; // side, width, bend, drift
layout(location=2) in vec4 ink;
layout(location=3) in vec2 when;
out float off, wide; out vec2 place; out vec4 color;
vec2 slope(vec2 p) { p /= ${CELL}.; return vec2(up(p + vec2(1, 0)) - up(p - vec2(1, 0)), up(p + vec2(0, 1)) - up(p - vec2(0, 1))) / ${2 * CELL}.; }
vec2 moved(vec2 p) {
  p.y += how.w * (1.7 * sin(p.x / 58. + time * .8 + p.y / 33.) + 1.1 * sin(p.x / 23. - time * .6 + p.y / 47.));
  vec2 s = slope(p) * 7.5 * how.z;
  return p - s / (1. + length(s) / 22.);
}
void main() {
  vec2 ahead = moved(at.xy + at.zw), behind = moved(at.xy - at.zw), p = moved(at.xy), way = normalize(ahead - behind + 1e-5);
  float steep = min(length(slope(at.xy)), 1.5) * how.z, w = how.y * (1. + .4 * steep) * dots;
  wide = max(w, 1.2); off = how.x * (wide * .5 + 1.); place = p;
  color = vec4(lit(ink.rgb, at.xy), min(ink.a * min(w / wide, 1.) * (1. + .35 * steep), 1.) * seen(when, at.xy));
  p += vec2(-way.y, way.x) * off / dots;
  gl_Position = vec4(p / size * vec2(2., -2.) + vec2(-1., 1.), 0., 1.);
}`;
const CALM = `uniform sampler2D calm; float pale(vec2 p) { return 1. - texture(calm, (p / ${CELL}. + .5) / cells).r; }`;
const LINE_FRAGMENT = `${SKIN}
${CALM}
in float off, wide; in vec2 place; in vec4 color; out vec4 o;
void main() { float light = pale(place), c = clamp(wide * .5 - abs(off) + .5, 0., 1.) * color.a * light * light; o = vec4(color.rgb * c, c); }`;
const WAVE_VERTEX = `${SKIN}
out vec2 place;
void main() { vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1); place = c * size; gl_Position = vec4(c * vec2(2., -2.) + vec2(-1., 1.), 0., 1.); }`;
const WAVE_FRAGMENT = `${SKIN}
${CALM}
uniform vec4 inks[2], sways[6]; uniform vec3 shape[2]; uniform vec2 when; // shape: every, width, tilt
in vec2 place; out vec4 o;
float smoothUp(vec2 p) { // Between the cells it is round, or the lines would have corners.
  vec2 q = p / ${CELL}., i = floor(q), f = q - i, f2 = f * f, f3 = f2 * f;
  vec2 b = (4. - 6. * f2 + 3. * f3) / 6., d = f3 / 6., g0 = (1. - 3. * f + 3. * f2 - f3) / 6. + b, g1 = 1. - g0, s = i - 1. + b / g0, t = i + 1. + d / g1;
  return g0.y * (g0.x * up(s) + g1.x * up(vec2(t.x, s.y))) + g1.y * (g0.x * up(vec2(s.x, t.y)) + g1.x * up(t));
}
void main() {
  float high = smoothUp(place), light = pale(place), here = seen(when, place);
  if (here < .004) discard;
  vec2 lean = vec2(dFdx(high), dFdy(high)) * dots; float steep = min(length(lean), 1.6);
  o = vec4(0.);
  for (int i = 0; i < 2; i++) {
    float h = place.y + place.x * shape[i].z + high;
    for (int j = 0; j < 3; j++) { vec4 s = sways[i * 3 + j]; h += s.x * sin(place.x / s.y + place.y / s.z + time * s.w); }
    float grade = length(vec2(dFdx(h), dFdy(h))) * dots, every = shape[i].x;
    float width = shape[i].y * (1. + .5 * sin(place.x / 67. + place.y / 41. + float(i) * 2.) + .4 * steep);
    float away = (.5 - abs(fract(h / every) - .5)) * every / max(grade, .2);
    float line = clamp((width * .5 - away) * dots + .5, 0., 1.) * min(width * dots, 1.);
    line = mix(line, min(width * grade / every, 1.), smoothstep(.55, 1., grade / every / dots * 2.)); // Closer than pixels, they're a tone.
    float a = min(inks[i].a * (1. + .3 * steep), 1.) * line * light * here;
    o = vec4(lit(inks[i].rgb, place) * a, a) + o * (1. - a);
  }
  o *= min(1., mix(1., .4, min(1., (1. - light) * 1.7)) * here / max(o.a, .001)); // Under small print a crest that is all ink stays readable.
}`;

/** Two corners for each point, and two triangles from one point to the next. */
function laidOut(lines: Line[]): { corners: Float32Array; order: Uint32Array } {
  const many = lines.reduce((all, { points }) => all + points.length, 0);
  const corners = new Float32Array(many * 28), order = new Uint32Array(Math.max(0, many - lines.length) * 6);
  let c = 0, o = 0, n = 0;
  for (const { points, ink, bend, drift, when = [0, 0] } of lines) {
    points.forEach(([x, y, width, own], i) => {
      const [ax, ay] = points[Math.max(0, i - 1)], [bx, by] = points[Math.min(points.length - 1, i + 1)];
      const length = Math.hypot(bx - ax, by - ay) || 1;
      for (const side of [-1, 1]) {
        corners.set([x, y, (bx - ax) / length, (by - ay) / length, side, width, bend, drift, ...(own ?? ink), ...when], c);
        c += 14;
      }
      if (i) {
        order.set([n - 2, n - 1, n, n - 1, n + 1, n], o);
        o += 6;
      }
      n += 2;
    });
  }
  return { corners, order };
}

export type Skin = ReturnType<typeof skinOf>;
/** The skin itself: how high it stands in each cell, and how fast it is rising. */
export function skinOf(width: number, height: number) {
  const cols = Math.ceil(width / CELL) + 1, rows = Math.ceil(height / CELL) + 1;
  const up = new Float32Array(cols * rows), speed = new Float32Array(cols * rows);
  return {
    cols, rows, up,
    /** Speeds it up round a place, as a finger does. */
    push(x: number, y: number, radius: number, much: number) {
      const reach = radius * 2.6, r2 = radius * radius;
      for (let j = Math.max(0, Math.ceil((y - reach) / CELL)); j <= Math.min(rows - 1, (y + reach) / CELL); j++)
        for (let i = Math.max(0, Math.ceil((x - reach) / CELL)); i <= Math.min(cols - 1, (x + reach) / CELL); i++)
          speed[j * cols + i] += much * Math.exp(-((i * CELL - x) ** 2 + (j * CELL - y) ** 2) / r2);
    },
    /** The same along a whole column. */
    sweep(x: number, radius: number, much: number) {
      for (let i = Math.max(0, Math.ceil((x - radius * 2.6) / CELL)); i <= Math.min(cols - 1, (x + radius * 2.6) / CELL); i++) {
        const here = much * Math.exp(-(((i * CELL - x) / radius) ** 2));
        for (let j = 0; j < rows; j++) speed[j * cols + i] += here;
      }
    },
    /** Moves it on, and says how high it stands at most. */
    run(seconds: number): number {
      const pull = (FAST / CELL) ** 2, keep = Math.exp(-LOSS * seconds);
      for (let j = 0, n = 0; j < rows; j++) for (let i = 0; i < cols; i++, n++) {
        const here = up[n], left = i ? up[n - 1] : here, right = i < cols - 1 ? up[n + 1] : here, over = j ? up[n - cols] : here, under = j < rows - 1 ? up[n + cols] : here;
        speed[n] = (speed[n] + (pull * (left + right + over + under - 4 * here) - STIFF * here) * seconds) * keep;
      }
      let most = 0;
      for (let n = 0; n < up.length; n++) {
        up[n] = Math.max(-40, Math.min(40, up[n] + speed[n] * seconds));
        most = Math.max(most, Math.abs(up[n]));
      }
      return most;
    },
    flat() {
      up.fill(0);
      speed.fill(0);
    },
  };
}

/** The hand pushes the skin along its way. A quick stroke touches each place for a moment only, so it pushes harder. */
export function stroke(skin: Skin, hand: Hand, dt: number, share: number) {
  const { x, y } = hand, went = hand.step(dt, share, 16), fast = Math.min(went / dt / 420, 3.2), spots = Math.max(1, Math.ceil(went / 6));
  if (hand.press > 0.02) for (let k = 1; k <= spots; k++)
    skin.push(x + ((hand.x - x) * k) / spots, y + ((hand.y - y) * k) / spots, TIP, (PUSH * (1 + 0.7 * fast) * hand.press * dt) / spots);
}

export type Field = {
  /** Other lines, for another size. */
  draw: (look: FieldLook) => void;
  /** The cursor or the finger, in the field's own pixels. */
  touch: (x: number, y: number) => void;
  leave: () => void;
  /** A click: a ring runs out from it. */
  tap: (x: number, y: number) => void;
  /** One wave runs through from left to right. */
  wave: () => void;
  set: (what: { voice?: number; calm?: Calm[]; still?: boolean; turn?: number }) => void;
  dispose: () => void;
};

/** Null where the browser can't draw it: what lies under the canvas has to do then. */
export function waveField(canvas: HTMLCanvasElement, first: FieldLook): Field | null {
  const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: "low-power" });
  if (!gl) return null;
  const build = (...codes: [vertex: string, fragment: string]) => {
    const program = gl.createProgram()!;
    codes.forEach((code, i) => {
      const shader = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER)!;
      gl.shaderSource(shader, code);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    });
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      console.warn("The lines can't be drawn here.", gl.getProgramInfoLog(program), ...gl.getAttachedShaders(program)!.map((one) => gl.getShaderInfoLog(one)));
      return null;
    }
    gl.useProgram(program);
    const places = new Map<string, WebGLUniformLocation | null>();
    const at = (name: string) => (places.has(name) || places.set(name, gl.getUniformLocation(program, name)), places.get(name)!);
    gl.uniform1i(at("skin"), 0);
    gl.uniform1i(at("calm"), 1);
    return { program, at, time: at("time"), turn: at("turn") };
  };
  type Built = NonNullable<ReturnType<typeof build>>;
  let ofLines: Built, ofWaves: Built;
  /** All that lives on the graphics card. Once more if that has started anew. */
  const setUp = (): boolean => {
    const lines = build(LINE_VERTEX, LINE_FRAGMENT), waves = build(WAVE_VERTEX, WAVE_FRAGMENT);
    if (!lines || !waves) return false;
    [ofLines, ofWaves] = [lines, waves];
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    for (const i of [0, 1, 2, 3]) {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, i < 3 ? 4 : 2, gl.FLOAT, false, 56, i * 16);
    }
    for (const i of [1, 0]) {
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      for (const [what, how] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, what, how);
    }
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    return true;
  };
  if (!setUp()) return null;

  let look = first, skin = skinOf(first.width, first.height);
  let still = false, seen = true, gone = false, lost = false, frame = 0, last = 0, time = 0, most = 0, calm: Calm[] = [];
  let voice = 0, wanted = 0, front = Infinity, turn = 0, turns = false;
  const hand = handOn(), sharp = () => Math.min(window.devicePixelRatio || 1, 2);
  let dots = 0;

  const canBeSeen = ([middle, reach]: When) => !reach || Math.abs(turn - middle) < reach + 0.2; // The last .05 would be a two-hundredth of its ink.
  let parts: { when: When; from: number; to: number }[] = []; // Lines that come and go together.
  let passes: { when: When; inks: number[]; shape: number[]; sways: number[] }[] = [];
  const paint = () => {
    turns = false;
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16F, skin.cols, skin.rows, 0, gl.RED, gl.FLOAT, skin.up);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(ofWaves.program);
    gl.uniform1f(ofWaves.time, time);
    gl.uniform1f(ofWaves.turn, turn);
    for (const { when, inks, shape, sways } of passes) {
      if (!canBeSeen(when)) continue;
      gl.uniform2fv(ofWaves.at("when"), when);
      gl.uniform4fv(ofWaves.at("inks"), inks);
      gl.uniform3fv(ofWaves.at("shape"), shape);
      gl.uniform4fv(ofWaves.at("sways"), sways);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    gl.useProgram(ofLines.program);
    gl.uniform1f(ofLines.time, time);
    gl.uniform1f(ofLines.turn, turn);
    for (const { when, from, to } of parts) if (canBeSeen(when)) gl.drawElements(gl.TRIANGLES, to - from, gl.UNSIGNED_INT, from * 4);
  };

  const move = (passed: number) => inSteps(passed, (dt, share) => {
    stroke(skin, hand, dt, share);
    if (look.mouth && voice > 0.02) skin.push(look.mouth[0], look.mouth[1], 15, 15000 * voice * Math.sin(time * 38) * dt);
    if (front < look.width + 60) skin.sweep((front += dt * 620), 15, 11000 * dt);
    time += dt;
    most = skin.run(dt);
  });
  const busy = () => turns || hand.here || hand.press > 0.02 || most > 0.12 || voice > 0.02 || front < look.width + 60;
  const step = (now: number) => {
    frame = 0;
    if (gone || lost || still || !seen) return;
    frame = requestAnimationFrame(step);
    if (!busy() && now - last < 31) return; // By itself it wanders so slowly that half the frames will do.
    const passed = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (passed <= 0) return;
    if (sharp() !== dots) draw(look); // Another zoom, or the window has gone to another screen.
    voice += (wanted - voice) * (1 - Math.exp(-passed * 9));
    if (busy()) move(passed);
    else {
      if (most) skin.flat();
      most = 0;
      time += passed;
    }
    paint();
  };
  const go = () => {
    if (!frame && !gone && !lost && !still && seen) {
      last = performance.now();
      frame = requestAnimationFrame(step);
    }
  };

  const hush = () => {
    const { cols, rows } = skin, tones = new Uint8Array(cols * rows);
    for (const { x, y, width, height, strength } of calm) for (let j = 0, n = 0; j < rows; j++) for (let i = 0; i < cols; i++, n++) {
      const away = Math.hypot(Math.max(x - i * CELL, i * CELL - x - width, 0), Math.max(y - j * CELL, j * CELL - y - height, 0));
      const t = Math.min(1, away / 16);
      tones[n] = Math.max(tones[n], 255 * strength * (1 - t * t * (3 - 2 * t)));
    }
    gl.activeTexture(gl.TEXTURE1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, cols, rows, 0, gl.RED, gl.UNSIGNED_BYTE, tones);
    gl.activeTexture(gl.TEXTURE0);
  };
  const draw = (next: FieldLook) => {
    look = next;
    const { width, height } = look;
    dots = sharp();
    skin = skinOf(width, height);
    canvas.width = Math.round(width * dots);
    canvas.height = Math.round(height * dots);
    gl.viewport(0, 0, canvas.width, canvas.height);
    const { corners, order } = laidOut(look.lines);
    gl.bufferData(gl.ARRAY_BUFFER, corners, gl.STATIC_DRAW);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, order, gl.STATIC_DRAW);
    parts = [];
    let from = 0;
    for (const { points, when = [0, 0] as const } of look.lines) {
      const to = from + Math.max(0, points.length - 1) * 6, last = parts.at(-1);
      if (last && last.when[0] === when[0] && last.when[1] === when[1]) last.to = to;
      else parts.push({ when, from, to });
      from = to;
    }
    for (const { program, at } of [ofWaves, ofLines]) {
      gl.useProgram(program);
      gl.uniform2f(at("size"), width, height);
      gl.uniform2f(at("cells"), skin.cols, skin.rows);
      gl.uniform1f(at("dots"), dots);
      gl.uniform2f(at("shine"), look.foil ?? 0, look.gleam ?? 0);
      if (look.hues) gl.uniform3fv(at("hues"), look.hues.flat());
    }
    passes = (look.turned ?? (look.waves ? [{ waves: look.waves, when: [0, 0] as const }] : [])).map(({ waves, when }) => ({
      when, inks: waves.flatMap(({ ink }) => ink), shape: waves.flatMap(({ every, width: thick, tilt }) => [every, thick, tilt]), sways: waves.flatMap(({ sways }) => sways.flat()),
    }));
    hush();
    paint();
  };
  const watch = new IntersectionObserver(([entry]) => {
    seen = entry.isIntersecting;
    go();
  });
  watch.observe(canvas);
  // The graphics card can start anew while the page is open. Then the lines come back, and the card isn't left bare.
  const losing = (event: Event) => {
    if (!gone) event.preventDefault();
    lost = true;
  };
  const comes = () => {
    lost = gone || !setUp();
    if (lost) return;
    draw(look);
    go();
  };
  canvas.addEventListener("webglcontextlost", losing);
  canvas.addEventListener("webglcontextrestored", comes);
  draw(first);
  go();

  return {
    draw,
    touch(x, y) {
      hand.touch(x, y);
      go();
    },
    leave() {
      hand.here = false;
    },
    tap(x, y) {
      if (!still) skin.push(x, y, 14, 3000);
      most = 1;
      go();
    },
    wave() {
      if (!still) front = -40;
      go();
    },
    set(what) {
      if (what.voice !== undefined) wanted = what.voice;
      if (what.calm) {
        calm = what.calm;
        hush();
      }
      if (what.still !== undefined && what.still !== still) {
        still = what.still;
        skin.flat();
      }
      if (what.turn !== undefined && what.turn !== turn) [turn, turns] = [what.turn, true];
      if (still) paint();
      go();
    },
    dispose() {
      gone = true;
      cancelAnimationFrame(frame);
      watch.disconnect();
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    },
  };
}
