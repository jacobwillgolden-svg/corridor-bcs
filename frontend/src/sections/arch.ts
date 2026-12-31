import blocksUrl from "../../../design/break/bridge-blocks.webp?url";
import { LIGHT } from "../light";
import { CELL, skinOf } from "../note/field";
import shape from "./arch.json";

/** The arch of blocks at the end of the page, for the cursor or a finger. Each block is a solid thing on a spring of its own, tied to the ones
 *  beside it: the one that is touched rises and turns to the hand, its neighbours follow, and all of it swings back. On its faces the lines
 *  of text run over the same skin as the waves of the note. The pieces come from tools/bridge_pictures.py. */

const [LEFT, TOP, RIGHT, BOTTOM] = shape.band, WIDE = RIGHT - LEFT, HIGH = BOTTOM - TOP;
const MANY = shape.blocks.length, LAMPS = shape.joints.length;
const UNIT = 1.6; // The skin is made for a card of 428 px. So one of its pixels is this many of the picture.
const RISE = 27, TURN = 0.3, GROW = 0.085;
const PULL = 95, TIE = 34, LOSS = 4.6; // The springs: about one and a half swings a second, and three until it's quiet.
const MESH = 24;

const COMMON = `#version 300 es
precision highp float; precision highp sampler2D;
uniform vec4 band; uniform float lamps[${LAMPS}]; uniform vec2 joints[${LAMPS}]; uniform vec3 core, glow;`;
const VERTEX = `${COMMON}
layout(location=0) in vec2 at;
uniform vec4 box; uniform vec2 middle, shift; uniform vec3 sides[3]; uniform mat3 turn; uniform float pivot, grow; uniform bool whole;
out vec2 place;
void main() {
  place = whole ? mix(band.xy, band.zw, at) : mix(box.xy, box.zw, at);
  vec2 p = place;
  if (!whole) {
    vec2 r = place - middle; vec3 one = vec3(1., r);
    vec3 solid = vec3(r, min(dot(sides[0], one), min(dot(sides[1], one), dot(sides[2], one))) - pivot);
    vec3 now = turn * solid;
    now.xy *= grow * (1. + (now.z - solid.z) / 1500.);
    p = middle + now.xy + shift;
  }
  vec2 c = (p - band.xy) / (band.zw - band.xy);
  gl_Position = vec4(c * vec2(2., -2.) + vec2(-1., 1.), 0., 1.);
}`;
const FRAGMENT = `${COMMON}
uniform sampler2D pieces, skin; uniform vec2 middle, cells; uniform vec3 sides[3]; uniform mat3 turn; uniform float row; uniform bool whole;
in vec2 place; out vec4 o;
float up(vec2 cell) { return textureLod(skin, (cell + .5) / cells, 0.).r; }
vec4 piece(vec2 p) { vec2 c = clamp((p - band.xy) / (band.zw - band.xy), .0005, .9995); return texture(pieces, vec2(c.x, (c.y + row) / 3.)); }
void main() {
  float lamp = 0.;
  for (int i = 0; i < ${LAMPS}; i++) { vec2 d = (place - joints[i]) / (whole ? 130. : 62.); float f = 1. + dot(d, d); lamp += lamps[i] / (f * f); }
  o = piece(place);
  if (whole) {
    vec2 e = min(place - band.xy, band.zw - place);
    o.a = clamp(min(e.x, e.y) / 14., 0., 1.);
    o.rgb += glow * lamp * (dot(o.rgb, vec3(.33)) * .75 + .02);
    return;
  }
  vec3 one = vec3(1., place - middle), z = vec3(dot(sides[0], one), dot(sides[1], one), dot(sides[2], one));
  int here = z.x <= z.y && z.x <= z.z ? 0 : z.y <= z.z ? 1 : 2;
  vec3 side = sides[here];
  // The lines of text are pushed aside by the slope of the skin, each on its own side of the block: its edges stay straight, or it would be rubber.
  float room = 40.;
  for (int i = 0; i < 3; i++) if (i != here) room = min(room, (z[i] - z[here]) / length(sides[i].yz - side.yz));
  vec2 q = (place - band.xy) / ${(UNIT * CELL).toFixed(1)};
  vec2 s = vec2(up(q + vec2(1, 0)) - up(q - vec2(1, 0)), up(q + vec2(0, 1)) - up(q - vec2(0, 1))) / ${2 * CELL}. * 4.4 * ${UNIT.toFixed(1)};
  s /= 1. + length(s) / max(room * .55, .01);
  vec4 bent = piece(place + s);
  o.rgb = mix(o.rgb, bent.rgb, smoothstep(.8, 1., bent.a));
  // The side has turned in the light, which comes from above on the left.
  vec3 n = normalize(vec3(-side.yz, 1.));
  o.rgb *= 1. + 1.5 * dot(turn * n - n, normalize(vec3(-.5, -.75, .45)));
  float own = smoothstep(.06, .4, max(o.r, max(o.g, o.b)) - min(o.r, min(o.g, o.b))); // What shines by itself has a colour. Paper has none.
  o.rgb += lamp * (own * (o.rgb * .55 + core * .16 * o.g) + (1. - own) * glow * dot(o.rgb, vec3(.33)) * .7);
}`;

export type Arch = { still: (still: boolean) => void; pass: () => void; dispose: () => void };

/** `scene` holds the picture, and `lights` are the lights over its joints. The hand counts anywhere in `room`, since words lie over the picture. */
export function standArch(canvas: HTMLCanvasElement, scene: HTMLElement, room: HTMLElement, lights: HTMLElement[], stands: boolean): Arch | null {
  const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: "low-power" });
  if (!gl) return null;
  const program = gl.createProgram()!;
  [VERTEX, FRAGMENT].forEach((code, i) => {
    const shader = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER)!;
    gl.shaderSource(shader, code);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  });
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    console.warn("The arch stays still here.", gl.getProgramInfoLog(program), ...gl.getAttachedShaders(program)!.map((one) => gl.getShaderInfoLog(one)));
    return null;
  }
  gl.useProgram(program);
  const at = (name: string) => gl.getUniformLocation(program, name);
  const to = Object.fromEntries(["box", "middle", "shift", "sides", "turn", "pivot", "grow", "whole", "row", "lamps"].map((name) => [name, at(name)]));
  gl.uniform4f(at("band"), LEFT, TOP, RIGHT, BOTTOM);
  gl.uniform2fv(at("joints"), shape.joints.flat());
  gl.uniform3fv(at("core"), LIGHT.core);
  gl.uniform3fv(at("glow"), LIGHT.glow);
  gl.uniform1i(at("skin"), 1);

  const corners = Array.from({ length: (MESH + 1) ** 2 }, (_, n) => [(n % (MESH + 1)) / MESH, Math.floor(n / (MESH + 1)) / MESH]).flat();
  const order = Array.from({ length: MESH ** 2 }, (_, n) => { const a = n + Math.floor(n / MESH), b = a + MESH + 1; return [a, a + 1, b, a + 1, b + 1, b]; }).flat();
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(corners), gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(order), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  for (const i of [1, 0]) {
    gl.activeTexture(gl.TEXTURE0 + i);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    for (const [what, how] of [[gl.TEXTURE_MIN_FILTER, i ? gl.LINEAR : gl.LINEAR_MIPMAP_LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, what, how);
  }
  gl.enable(gl.BLEND);
  gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

  const skin = skinOf(WIDE / UNIT, HIGH / UNIT);
  gl.uniform2f(at("cells"), skin.cols, skin.rows);
  // Outwards from the arch, and how free each one is: the two at its feet stand in the gravel.
  const blocks = shape.blocks.map(({ middle: [x, y], ...rest }, i) => {
    const [ax] = shape.blocks[Math.max(0, i - 1)].middle, [bx] = shape.blocks[Math.min(MANY - 1, i + 1)].middle;
    const [, ay] = shape.blocks[Math.max(0, i - 1)].middle, [, by] = shape.blocks[Math.min(MANY - 1, i + 1)].middle, long = Math.hypot(bx - ax, by - ay);
    return { ...rest, x, y, out: [(by - ay) / long, -(bx - ax) / long], free: i && i < MANY - 1 ? 1 : 0.22, now: [0, 0, 0], speed: [0, 0, 0] };
  });
  const lamps = new Float32Array(LAMPS), passing = new Float32Array(LAMPS);
  const hand = { x: 0, y: 0, toX: 0, toY: 0, here: false, press: 0 };
  let still = stands, seen = true, gone = false, ready = false, frame = 0, last = 0, most = 0, passes = Infinity;

  const paint = () => {
    gl.activeTexture(gl.TEXTURE1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16F, skin.cols, skin.rows, 0, gl.RED, gl.FLOAT, skin.up);
    gl.activeTexture(gl.TEXTURE0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform1fv(to.lamps, lamps);
    gl.uniform1i(to.whole, 1);
    gl.uniform1f(to.row, 0);
    gl.drawElements(gl.TRIANGLES, order.length, gl.UNSIGNED_SHORT, 0);
    gl.uniform1i(to.whole, 0);
    for (let i = MANY - 1; i >= 0; i--) { // Each one lies over the next.
      const { x, y, box, sides, out, free, now: [rise, across, along] } = blocks[i];
      const a = across * TURN * free, b = along * TURN * free, [sa, ca, sb, cb] = [Math.sin(a), Math.cos(a), Math.sin(b), Math.cos(b)];
      gl.uniform4fv(to.box, box);
      gl.uniform2f(to.middle, x, y);
      gl.uniform3fv(to.sides, sides.flat());
      gl.uniform1f(to.pivot, Math.min(...sides.map(([deep]) => deep)) - 55); // It turns about its own middle, behind the face.
      gl.uniformMatrix3fv(to.turn, false, [ca, -sa * sb, -sa * cb, 0, cb, -sb, sa, ca * sb, ca * cb]);
      gl.uniform1f(to.grow, 1 + GROW * rise * free);
      gl.uniform2f(to.shift, out[0] * RISE * rise * free, out[1] * RISE * rise * free);
      gl.uniform1f(to.row, 1 + (i % 2));
      gl.drawElements(gl.TRIANGLES, order.length, gl.UNSIGNED_SHORT, 0);
    }
    lights.forEach((light, i) => light.style.setProperty("--near", Math.min(1, lamps[i]).toFixed(3)));
  };

  const near = (x: number, y: number, reach: number) => Math.exp(-((hand.x - x) ** 2 + (hand.y - y) ** 2) / reach ** 2) * hand.press;
  const move = (passed: number) => {
    const steps = Math.ceil(passed / 0.0085), dt = passed / steps;
    most = 0;
    for (let n = 0; n < steps; n++) {
      const { x, y } = hand, follow = 1 - Math.exp(-dt * 26);
      hand.x += (hand.toX - x) * follow;
      hand.y += (hand.toY - y) * follow;
      hand.press += ((hand.here ? 1 : 0) - hand.press) * Math.min(1, dt * 12);
      passes += dt;
      for (let i = 0; i < LAMPS; i++) {
        const [jx, jy] = shape.joints[i], wants = near(jx, jy, 125), since = passes - 0.5 - i * 0.19;
        passing[i] = since > 0 && since < 1.2 ? Math.exp(-since * 4) * 0.8 : 0;
        lamps[i] += (Math.max(wants, passing[i]) - lamps[i]) * Math.min(1, dt * (wants > lamps[i] ? 14 : 4));
      }
      if (!still) {
        const before = blocks.map(({ now }) => [...now]);
        blocks.forEach(({ x, y, now, speed }, i) => {
          const touched = near(x, y, 92), since = passes - 0.42 - i * 0.19;
          const wants = [touched, touched * Math.max(-1, Math.min(1, (hand.x - x) / 62)), touched * Math.max(-1, Math.min(1, (hand.y - y) / 62))];
          if (since > 0 && since < 0.12) wants[0] += 2.2; // The light that goes over gives each one a small push.
          for (let k = 0; k < 3; k++) {
            const beside = (before[i - 1]?.[k] ?? before[i][k]) + (before[i + 1]?.[k] ?? before[i][k]) - 2 * before[i][k];
            speed[k] = (speed[k] + (PULL * (wants[k] - now[k]) + TIE * beside) * dt) * Math.exp(-LOSS * dt);
            now[k] += speed[k] * dt;
            most = Math.max(most, Math.abs(now[k]), Math.abs(speed[k]) / 10);
          }
        });
        const went = Math.hypot(hand.x - x, hand.y - y) / UNIT, stroke = Math.min(went / dt / 420, 3.2), spots = Math.max(1, Math.ceil(went / 6));
        if (hand.press > 0.02 && hand.x > LEFT && hand.x < RIGHT && hand.y > TOP && hand.y < BOTTOM) for (let k = 1; k <= spots; k++)
          skin.push((x + ((hand.x - x) * k) / spots - LEFT) / UNIT, (y + ((hand.y - y) * k) / spots - TOP) / UNIT, 15, (17000 * (1 + 0.7 * stroke) * hand.press * dt) / spots);
        most = Math.max(most, skin.run(dt) / 40);
      }
    }
    most = Math.max(most, ...lamps);
  };
  const step = (now: number) => {
    frame = 0;
    if (gone || !seen || !ready) return;
    const passed = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (passed > 0) {
      move(passed);
      if (!hand.here && most < 0.004 && passes > 3) { // At rest it is the picture that lies below, to the pixel.
        skin.flat();
        lamps.fill(0);
        for (const { now, speed } of blocks) now.fill(0), speed.fill(0);
        hand.press = 0;
        return paint();
      }
      paint();
    }
    frame = requestAnimationFrame(step);
  };
  const go = () => {
    if (frame || gone || !seen || !ready) return;
    last = performance.now();
    frame = requestAnimationFrame(step);
  };

  const touch = (clientX: number, clientY: number) => {
    const { left, top, width } = scene.getBoundingClientRect(), dot = shape.wide / width;
    [hand.toX, hand.toY] = [(clientX - left) * dot, (clientY - top) * dot];
    if (!hand.here && hand.press < 0.05) [hand.x, hand.y] = [hand.toX, hand.toY];
    const close = hand.toX > LEFT - 80 && hand.toX < RIGHT + 80 && hand.toY > TOP - 80 && hand.toY < BOTTOM + 80;
    hand.here = close;
    if (close) go();
  };
  const leave = () => (hand.here = false);
  const cursor = (event: PointerEvent) => event.pointerType !== "touch" && touch(event.clientX, event.clientY);
  // Of a finger it only takes note: the page scrolls under it as ever.
  const finger = ({ touches: [one] }: TouchEvent) => one && touch(one.clientX, one.clientY);
  const quiet = { passive: true };
  room.addEventListener("pointermove", cursor, quiet);
  room.addEventListener("pointerleave", leave, quiet);
  room.addEventListener("touchstart", finger, quiet);
  room.addEventListener("touchmove", finger, quiet);
  room.addEventListener("touchend", leave, quiet);
  room.addEventListener("touchcancel", leave, quiet);

  const resize = () => {
    const dots = Math.min(window.devicePixelRatio || 1, 2), width = Math.min(WIDE * 1.25, canvas.clientWidth * dots);
    if (!width || Math.abs(canvas.width - width) < 2) return;
    canvas.width = Math.round(width);
    canvas.height = Math.round((width * HIGH) / WIDE);
    gl.viewport(0, 0, canvas.width, canvas.height);
    if (ready) paint();
  };
  const sizes = new ResizeObserver(resize);
  sizes.observe(canvas);
  const watch = new IntersectionObserver(([entry]) => {
    seen = entry.isIntersecting;
    if (hand.here || most > 0.004) go();
  });
  watch.observe(canvas);
  const lost = (event: Event) => {
    event.preventDefault();
    gone = true;
    canvas.style.opacity = "0";
  };
  canvas.addEventListener("webglcontextlost", lost);

  const image = new Image();
  image.src = blocksUrl;
  image.decode().then(
    () => {
      if (gone) return;
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
      gl.generateMipmap(gl.TEXTURE_2D);
      ready = true;
      resize();
      paint();
      canvas.style.opacity = "1";
      if (passes < 3 || hand.here) go();
    },
    () => console.warn("The arch stays still here: its pieces didn't come."),
  );

  return {
    still(now) {
      still = now;
      if (still) {
        skin.flat();
        for (const { now, speed } of blocks) now.fill(0), speed.fill(0);
        if (ready) paint();
      }
    },
    pass() {
      passes = 0;
      go();
    },
    dispose() {
      gone = true;
      cancelAnimationFrame(frame);
      sizes.disconnect();
      watch.disconnect();
      canvas.removeEventListener("webglcontextlost", lost);
      for (const [name, act] of [["pointermove", cursor], ["pointerleave", leave], ["touchstart", finger], ["touchmove", finger], ["touchend", leave], ["touchcancel", leave]] as const) room.removeEventListener(name, act as EventListener);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    },
  };
}
