/** Paper money under a hand: the corner next to it curls up, the sheet folds softly and swings back. Each note is the picture that lies there
 *  already, laid on a mesh: only its shape, its shadow and the light on it change. One hidden canvas draws for all notes, and what it drew is
 *  copied to where the note lies, in the shade and in the sun. This file is fetched when a hand first comes near the money. */
import { inSteps } from "../note/steps.ts";
import { isStill } from "../ui/motion";
import { matrixTo } from "./flat";

type Point = [x: number, y: number];
type Quad = [Point, Point, Point, Point]; // Clockwise from the top left, in the picture's own pixels.
/** `outline`: the sheet's edge where other paper lies round it. `fan`: so many sheets come up, and the picture stays under them. `rim`: its lower
 *  edge is behind the front of the drawer. `under`: the next note, of the same print, or plain where another one lies there. */
type Sheet = { quad: Quad; outline?: Point[]; fan?: number; rim?: boolean; felt?: string; under?: Quad; plain?: boolean };

const onRim = (x: number): Point => [x, 128 - 0.0805 * (x - 170)];
const inDrawer = (left: Point, right: Point, lower: [number, number], more: Partial<Sheet> = {}): Sheet => ({ quad: [left, right, onRim(lower[1]), onRim(lower[0])], rim: true, felt: "#050805", ...more });
const alone = (down: number) => inDrawer([117, 77 + down], [385, 53 + down], [113, 393]); // Each lies a hair higher or lower.
const DRAWER: Record<string, Sheet> = {
  1: alone(-0.5), 10: alone(1.1), 20: alone(2.3), 50: alone(-1.1), 100: alone(0.3),
  bundle: inDrawer([161, 90.5], [417, 78.5], [151, 423], { fan: 3 }),
  three: inDrawer([133, 69], [399, 51], [129, 405], { under: [[117, 53], [384, 34], onRim(393), onRim(110)] }),
  two: inDrawer([131, 68], [397, 55], [127, 404], { under: [[105, 58], [370, 29], onRim(382), onRim(99)] }),
  "two-fifty": inDrawer([137, 64], [400, 50], [130, 405], { under: [[115, 52], [384, 33], onRim(393), onRim(108)], plain: true }),
};
// The loose note on top of a bundle, as it is drawn on the one of ten. On the others it is a little further on.
const LOOSE: Point[] = [[80, 14], [110, 18], [150, 23.5], [200, 27], [250, 27], [300, 24.5], [340, 23], [376, 23], [379, 69], [330, 74], [280, 78], [230, 80.5], [180, 82], [130, 81.5], [90, 80], [50, 79]];
const LOOSE_RIGHT: Point[] = [[48, 3], [80, 11], [120, 18], [160, 23.5], [200, 27], [250, 28.5], [290, 28], [329, 28], [369, 67], [320, 70], [270, 71], [220, 70.5], [170, 68], [120, 64.5], [85, 62], [64, 62]];
const STACKS: Record<string, { from: Point[]; quad: Quad }> = {
  "usd-100-bundle-10": { from: LOOSE, quad: [[80, 14], [376, 23], [379, 69], [50, 79]] },
  "usd-100-bundle-25": { from: LOOSE, quad: [[88, 13], [383, 22.5], [386, 67.5], [59, 77]] },
  "usd-100-bundle-50": { from: LOOSE, quad: [[95, 13], [391, 21.5], [394, 66.5], [66, 76]] },
  "usd-100-bundle-10-right": { from: LOOSE_RIGHT, quad: [[48, 3], [329, 28], [369, 67], [64, 62]] },
  "usd-100-bundle-25-right": { from: LOOSE_RIGHT, quad: [[48, 2.5], [329, 27.5], [370, 66.5], [64, 60]] },
  "usd-100-bundle-50-right": { from: LOOSE_RIGHT, quad: [[48, 2], [331, 26.5], [371, 65], [64, 59]] },
};

/** From a place on the sheet, 0 to 1, to its place in the picture, as nine numbers. */
function laid(quad: Quad): number[] {
  const m = matrixTo(1, 1, quad).slice(9, -1).split(",").map(Number);
  return [m[0], m[1], m[3], m[4], m[5], m[7], m[12], m[13], m[15]];
}
const to = (m: number[], u: number, v: number): Point => {
  const w = m[2] * u + m[5] * v + m[8];
  return [(m[0] * u + m[3] * v + m[6]) / w, (m[1] * u + m[4] * v + m[7]) / w];
};
/** And back again. */
function flat(m: number[], x: number, y: number): Point {
  const a = m[0] - x * m[2], b = m[3] - x * m[5], c = x * m[8] - m[6], d = m[1] - y * m[2], e = m[4] - y * m[5], f = y * m[8] - m[7], all = a * e - b * d;
  return [(c * e - b * f) / all, (a * f - c * d) / all];
}

const TOLD = `#version 300 es
precision highp float;
uniform mat3 lies; uniform vec2 box, size, pic, corner, hand, falls; uniform vec4 curls; uniform vec3 fan; uniform float fold, rim, sun;`;
const SHEET = `${TOLD}
// lies: sheet to picture. box: the sheet's size. fan: lift, turn, aside.
vec3 bent(vec2 uv) {
  vec2 p = uv * box, by = vec2(0.); float z = 0., L = box.y * .72 + 12.;
  for (int k = 0; k < 4; k++) {
    vec2 c = vec2(k & 1, k >> 1), way = normalize(mix(vec2(1., .8), vec2(-1., -.8), c));
    float t = clamp(1. - dot(p - c * box, way) / L, 0., 1.4), much = curls[k] * mix(1., .55, c.y);
    z += much * L * .34 * t * t; by += way * much * L * .2 * t * t;
  }
  float x = box.x * (.5 + .3 * (hand.x - .5)), t = max(0., 1. - abs(p.x - x + .22 * (p.y - box.y * .5)) / (box.x * .34));
  z += fold * box.x * .036 * pow(t, 1.3) + fan.x * (.45 + .55 * (1. - uv.y));
  float keeps = rim > 0. ? smoothstep(1., .35, uv.y) : 1.;
  p += by * keeps - vec2(0., box.y); float a = fan.y * mix(1., keeps, rim);
  return vec3((mat2(cos(a), sin(a), -sin(a), cos(a)) * p + vec2(fan.z * keeps, box.y)) / box, z * keeps);
}
vec4 seen(vec2 at) { at = (at + corner) / size * vec2(2., -2.) + vec2(-1., 1.); return vec4(at, 0., 1.); }
vec2 grid(float more) { ivec2 q = ivec2(gl_VertexID % 6, gl_VertexID / 6); ivec2 cell = ivec2(q.y % 40, q.y / 40);
  int i = q.x; vec2 c = vec2(i == 1 || i == 2 || i == 4, i == 2 || i == 4 || i == 5);
  return mix(vec2(-more), vec2(1. + more), (vec2(cell) + c) / vec2(40., 20.)); }`;
const PAPER_VERTEX = `${SHEET}
out vec3 at; out vec2 uv, down, spot; out float light;
void main() {
  uv = grid(.035); vec3 b = bent(uv), g = lies * vec3(b.xy, 1.); at = lies * vec3(uv, 1.); down = vec2(b.y, b.z);
  vec2 e = vec2(1.5) / box; float along = (bent(uv + vec2(e.x, 0.)).z - bent(uv - vec2(e.x, 0.)).z) / 3., over = (bent(uv + vec2(0., e.y)).z - bent(uv - vec2(0., e.y)).z) / 3.;
  light = clamp(1. + along * mix(.75, .95, sun) - over * mix(.28, .5, sun), .5, 1.26);
  spot = g.xy / g.z - vec2(0., b.z); gl_Position = seen(spot);
}`;
const PAPER_FRAGMENT = `${TOLD}
uniform sampler2D art, mask; uniform vec3 back; uniform vec4 ring; uniform float here, next, plain; uniform vec2 gleam;
in vec3 at; in vec2 uv, down, spot; in float light; out vec4 o;
void main() {
  if (rim > 0. && down.x > 1.) discard;
  vec2 p = at.xy / at.z; float a = 0.; for (int i = 0; i < 4; i++) a += texture(mask, (p + vec2(i % 2, i / 2) * 1.2 - .6) / pic).r * .25;
  a = smoothstep(.2, .7, a); if (next > 0.) a = step(0., min(uv.x, uv.y)) * step(max(uv.x, uv.y), 1.) * smoothstep(0., .5, texture(mask, spot / pic).g); // The next note, only where this one lay.
  vec2 from = (uv - hand) * box; float far = length(from) + .001; // The lines ripple round the hand.
  p += from / far * vec2(1., .4) * ring.x * exp(-far * far / 1300.) * sin(far * .36 - ring.y);
  vec3 ink = gl_FrontFacing ? mix(texture(art, p / pic).rgb, back, plain) : back * .8; // Of its other side only plain paper is seen.
  float band = (uv.x - gleam.x + (uv.y - .5) * .22) / .13;
  o = vec4(min(ink * light * (1. + gleam.y * exp(-band * band)), 1.), 1.) * a * here;
}`;
const SHADOW_VERTEX = `${SHEET}
out vec2 uv; out float z;
void main() {
  uv = grid(.12); vec3 b = bent(uv), g = lies * vec3(b.xy, 1.); z = max(b.z, 0.);
  gl_Position = seen(g.xy / g.z + falls * z);
}`;
const SHADOW_FRAGMENT = `${TOLD}
uniform float here; in vec2 uv; in float z; out vec4 o;
void main() {
  vec2 p = min(uv, 1. - uv) * box; float soft = 1.5 + z * .42;
  o = vec4(0., 0., 0., here * mix(.68, .4, clamp(z / 36., 0., 1.)) * smoothstep(0., 4., z) * smoothstep(-soft, soft, p.x) * smoothstep(-soft, soft, p.y));
}`;
/** What stays on the stone or in the drawer when the note comes up. */
const GROUND_VERTEX = `${SHEET}
out vec2 p; void main() { vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1); p = c * size - corner; gl_Position = vec4(c * vec2(2., -2.) + vec2(-1., 1.), 0., 1.); }`;
const GROUND_FRAGMENT = `${TOLD}
uniform sampler2D art, mask, stone; uniform vec4 felt; uniform float here; in vec2 p; out vec4 o;
void main() {
  if (min(p.x, p.y) < 0. || p.x > pic.x || p.y > pic.y) discard;
  if (felt.a > 0.) { o = vec4(felt.rgb, 1.) * smoothstep(0., .5, texture(mask, p / pic).g) * here; return; }
  vec4 under = texture(stone, p / pic);
  o = mix(texture(art, p / pic), vec4(0., 0., 0., under.r), under.g);
}`;

const MARGIN = { side: 44, top: 74, low: 34 };
const CELLS = 40 * 20 * 6;

function press() {
  const canvas = document.createElement("canvas"), gl = canvas.getContext("webgl2", { premultipliedAlpha: true, antialias: true });
  if (!gl) return null;
  const build = (vertex: string, fragment: string) => {
    const program = gl.createProgram()!;
    for (const [kind, text] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]] as const) {
      const shader = gl.createShader(kind)!;
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error([gl.getProgramInfoLog(program), ...(gl.getAttachedShaders(program) ?? []).map((one) => gl.getShaderInfoLog(one))].join(" ") || "The paper can't be drawn.");
    const places = new Map<string, WebGLUniformLocation | null>();
    return { program, at: (name: string) => (places.has(name) || places.set(name, gl.getUniformLocation(program, name)), places.get(name)!) };
  };
  const paper = build(PAPER_VERTEX, PAPER_FRAGMENT), shadow = build(SHADOW_VERTEX, SHADOW_FRAGMENT), ground = build(GROUND_VERTEX, GROUND_FRAGMENT);
  gl.frontFace(gl.CW); // The picture is measured downwards.
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  const texture = (from: TexImageSource) => {
    const one = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, one);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, from);
    for (const [what, how] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, what, how);
    return one;
  };
  return { canvas, gl, paper, shadow, ground, texture };
}
type Press = NonNullable<ReturnType<typeof press>>;
let shared: Press | null | undefined;
const thePress = () => {
  if (shared === undefined || shared?.gl.isContextLost()) {
    try {
      shared = press();
    } catch (cause) {
      shared = null;
      console.warn("The notes lie flat.", cause);
    }
  }
  return shared;
};

/** A note that lies alone: where its paper is, and not its shadow. The shadow is black, and no paper is. In the shade
 *  dark print at the edge comes near it, so the note in the sun is asked too. */
function found(arts: HTMLCanvasElement[], width: number, height: number): { mask: HTMLCanvasElement; quad: Quad } {
  const all = arts.map((art) => art.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, width, height).data);
  const is = (x: number, y: number) => { const i = (y * width + x) * 4; return all.some((data) => data[i + 3] > 215 && data[i] + data[i + 1] + data[i + 2] > 62); };
  const across = Array.from({ length: height }, () => [width, -1]), down = Array.from({ length: width }, () => [height, -1]);
  // Two in a row, so that a grain in the shadow isn't paper.
  for (let y = 0; y < height; y++) for (let x = 0; x < width - 1; x++) if (is(x, y) && is(x + 1, y)) {
    across[y] = [Math.min(across[y][0], x), Math.max(across[y][1], x + 1)];
    for (const c of [x, x + 1]) down[c] = [Math.min(down[c][0], y), Math.max(down[c][1], y)];
  }
  const mask = sheet(width, height), to = mask.getContext("2d")!, out = to.createImageData(width, height);
  const ends = [Infinity, Infinity, Infinity, Infinity], quad = [[0, 0], [0, 0], [0, 0], [0, 0]] as Quad;
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    if (x < across[y][0] || x > across[y][1] || y < down[x][0] || y > down[x][1]) continue;
    out.data.fill(255, (y * width + x) * 4, (y * width + x) * 4 + 4);
    [x + 1.6 * y, 1.6 * y - x, -x - 1.6 * y, x - 1.6 * y].forEach((far, i) => far < ends[i] && ((ends[i] = far), (quad[i] = [x + (i === 1 || i === 2 ? 1 : 0), y + (i > 1 ? 1 : 0)])));
  }
  to.putImageData(out, 0, 0);
  return { mask, quad };
}
/** The stone without the note. In red how dark the shadow is there, in green where that counts: under the note and a little round it, so that nothing of
 *  its edge stays. What is hidden there is filled in from all round it, and the shadow at its lower edge goes on under it, as the sides of the note run. */
function stoneUnder(art: HTMLCanvasElement, { mask, lies }: Known) {
  const { width, height } = mask, edge = 8, wide = sheet(width + 2 * edge, height + 2 * edge), g = wide.getContext("2d", { willReadFrequently: true })!;
  const alphas = (draw: () => void) => (g.clearRect(0, 0, wide.width, wide.height), draw(), g.getImageData(0, 0, wide.width, wide.height));
  const covered = alphas(() => { for (let i = 0; i < 16; i++) g.drawImage(mask, edge + 3 * Math.cos((i * Math.PI) / 8), edge + 3 * Math.sin((i * Math.PI) / 8)); }).data;
  const told = alphas(() => g.drawImage(art, edge, edge)), { data } = told;
  const below = Array.from({ length: 401 }, (_, i) => { // How dark it is just under the lower edge, from the left to the right.
    for (let v = 0.6; v < 1.4; v += 0.005) {
      const [x, y] = to(lies, (i - 20) / 360, v), at = (Math.round(y + edge) * wide.width + Math.round(x + edge)) * 4;
      if (!covered[at + 3]) return data[at + 3] ?? 0;
    }
    return 0;
  }).map((_, i, all) => [-4, -2, 0, 2, 4].reduce((sum, by) => sum + (all[i + by] ?? 0) / 5, 0));
  for (let i = 0; i < data.length; i += 4) [data[i], data[i + 1], data[i + 2], data[i + 3]] = [data[i + 3], 0, 0, covered[i + 3] ? 0 : 255];
  g.putImageData(told, 0, 0);
  const steps = [wide]; // Smaller and smaller, until the gap is closed. Then each lies on the next smaller one.
  for (let last = wide; last.width > 3; steps.push(last)) {
    const next = sheet(Math.ceil(last.width / 2), Math.ceil(last.height / 2));
    next.getContext("2d")!.drawImage(last, 0, 0, next.width, next.height);
    last = next;
  }
  for (let i = steps.length - 2; i >= 0; i--) {
    const to = steps[i].getContext("2d")!;
    to.globalCompositeOperation = "destination-over";
    to.drawImage(steps[i + 1], 0, 0, steps[i].width, steps[i].height);
  }
  const all = g.getImageData(0, 0, wide.width, wide.height);
  for (let i = 0; i < all.data.length; i += 4) {
    if (covered[i + 3]) {
      const [u, v] = flat(lies, ((i / 4) % wide.width) + 0.5 - edge, Math.floor(i / 4 / wide.width) + 0.5 - edge), t = Math.min(1, Math.max(0, (v - 0.15) / 0.6));
      all.data[i] = Math.max(all.data[i], (below[Math.round(u * 360) + 20] ?? 0) * t * t * (3 - 2 * t));
    }
    [all.data[i + 1], all.data[i + 3]] = [covered[i + 3] ? 255 : 0, 255];
  }
  g.putImageData(all, 0, 0);
  const out = sheet(width, height);
  out.getContext("2d")!.drawImage(wide, -edge, -edge);
  return out;
}
function sheet(width: number, height: number) {
  return Object.assign(document.createElement("canvas"), { width, height });
}
function filled(width: number, height: number, outline: Point[], tone = "#fff", inner: Point[] = []) {
  const mask = sheet(width, height), g = mask.getContext("2d")!;
  g.globalCompositeOperation = "lighter";
  for (const [color, points] of [[tone, outline], ["#f00", inner]] as const) {
    g.fillStyle = color;
    g.beginPath();
    points.forEach(([x, y]) => g.lineTo(x, y));
    g.fill();
  }
  return mask;
}

type Shown = HTMLImageElement | HTMLCanvasElement;
function small(one: Shown, width: number, height: number) {
  const art = sheet(width, height);
  art.getContext("2d", { willReadFrequently: true })!.drawImage(one, 0, 0, width, height);
  return art;
}
type Known = { width: number; height: number; sheet: Sheet; lies: number[]; mask: HTMLCanvasElement };
const known = new WeakMap<Shown, Known>();
const ready = (one: Shown) => (one instanceof HTMLImageElement ? one.complete && one.naturalWidth > 0 : one.width > 0);

function know(one: Shown, layer: Element): Known {
  const before = known.get(one);
  if (before) return before;
  const width = Math.round(parseFloat(one.style.width)), height = Math.round(parseFloat(one.style.height)), name = one.dataset.paper!.replace(/^\d+ /, "");
  const stack = STACKS[name], loose = name.startsWith("register/") ? DRAWER[name.slice(9, -2)] : undefined;
  let kind: Sheet, mask: HTMLCanvasElement;
  if (stack) {
    const first = laid(STACKS[name.endsWith("-right") ? "usd-100-bundle-10-right" : "usd-100-bundle-10"].quad), now = laid(stack.quad);
    kind = { quad: stack.quad, fan: 3, outline: stack.from.map(([x, y]) => to(now, ...flat(first, x, y))) };
    mask = filled(width, height, kind.outline!);
  } else if (loose) {
    kind = loose;
    // In green, for what is seen under it, a little wider than the note, or a hair of its edge would stay behind. At the drawer's front it never moves.
    mask = filled(width, height, loose.quad.map(([x, y], i) => [x + (i === 1 || i === 2 ? 1.6 : -1.6), y - (i < 2 ? 1.6 : 2)]), "#0f0", loose.quad);
  } else {
    const paper = found([...layer.querySelectorAll<Shown>(`[data-paper="${one.dataset.paper}"]`)].filter(ready).map((each) => small(each, width, height)), width, height);
    kind = { quad: paper.quad };
    mask = paper.mask;
  }
  const all = { width, height, sheet: kind, lies: laid(kind.quad), mask };
  known.set(one, all);
  return all;
}

/** The colour of its bare paper: the lighter half of what is on it. */
function bare(art: HTMLCanvasElement, { lies }: Known): [number, number, number] {
  const g = art.getContext("2d")!, tones = Array.from({ length: 60 }, (_, i) => {
    const [x, y] = to(lies, 0.06 + 0.88 * ((i % 12) / 11), 0.1 + 0.7 * ((i / 12 | 0) / 4));
    return [...g.getImageData(Math.max(0, Math.min(art.width - 1, x)), Math.max(0, Math.min(art.height - 1, y)), 1, 1).data];
  }).sort((a, b) => b[1] - a[1]).slice(0, 20);
  return [0, 1, 2].map((i) => tones.reduce((all, tone) => all + tone[i], 0) / tones.length / 255) as [number, number, number];
}

/** A value on a spring: paper is light, so it swings a little before it lies. */
class Swing {
  at = 0;
  goal = 0;
  speed = 0;
  constructor(private pull: number, private loss: number) {}
  step(dt: number) {
    this.speed += ((this.goal - this.at) * this.pull - this.speed * this.loss) * dt;
    this.at += this.speed * dt;
  }
  get rests() {
    return Math.abs(this.goal - this.at) < 0.004 && Math.abs(this.speed) < 0.02;
  }
}
const GLOBE_ENDS = 747; // The marble under the globe's foot, in the hall's picture (globe.css). It lies in front of the counter, so no corner goes up there.
const LATER = 0.055; // Between one sheet of a bundle and the next, in seconds.

class Paper {
  readonly key: string;
  private copies: { from: Shown; sun: Element | null; to: HTMLCanvasElement }[] = [];
  private shines = "";
  private dots = 1;
  private room = 1; // How far the upper right corner may come up.
  private arts = new Map<boolean, { art: WebGLTexture; stone: WebGLTexture | null; back: [number, number, number] }>();
  private mask: WebGLTexture;
  private curls = Array.from({ length: 4 }, () => new Swing(105, 9));
  private fold = new Swing(95, 7.5);
  private sheets: Swing[];
  private glow = new Swing(60, 15);
  private hand = [new Swing(140, 20), new Swing(140, 20)];
  private band = new Swing(26, 8);
  private energy = 0;
  private time = 0;
  private late: { after: number; sheet: Swing; goal: number }[] = [];
  private held = false;
  private box: Point;
  private frame: { left: number; top: number; width: number; height: number };

  constructor(private press: Press, private top: Shown, layer: Element, private info: Known) {
    this.key = top.dataset.paper!;
    const { quad, fan = 0, rim } = info.sheet, wide = (Math.hypot(quad[1][0] - quad[0][0], quad[1][1] - quad[0][1]) + Math.hypot(quad[2][0] - quad[3][0], quad[2][1] - quad[3][1])) / 2;
    this.box = [wide, (wide / 2.35) * (rim ? (fan ? 0.45 : 0.75) : 1)];
    this.sheets = Array.from({ length: fan }, () => new Swing(70, 8));
    const corner = parseFloat(top.style.top) + quad[1][1], high = (this.box[1] * 0.72 + 12) * 0.34;
    if (!rim && parseFloat(top.style.left) + quad[1][0] > 1640 && document.querySelector(".globe")) this.room = Math.min(1, Math.max(0, (corner - (fan && 14) - GLOBE_ENDS) / high));
    this.mask = press.texture(info.mask)!;
    const xs = quad.map(([x]) => x), ys = quad.map(([, y]) => y);
    const left = Math.floor(Math.max(rim ? -99 : 0, Math.min(...xs)) - MARGIN.side), up = Math.floor(Math.min(...ys) - MARGIN.top);
    // The shadow of a note that lies alone is in its picture, so all of that has to fit.
    this.frame = { left: fan || rim ? left : Math.min(left, 0), top: fan || rim ? up : Math.min(up, 0), width: 0, height: 0 };
    this.frame.width = Math.ceil(Math.max(...xs, fan || rim ? 0 : info.width) + MARGIN.side) - this.frame.left;
    this.frame.height = Math.ceil(Math.max(...ys, fan || rim ? 0 : info.height) + MARGIN.low) - this.frame.top;
    for (const from of layer.querySelectorAll<Shown>(`[data-paper="${this.key}"]`)) {
      const sun = from.closest(".sun");
      if (!ready(from)) continue;
      if (!this.arts.has(!!sun)) {
        const art = small(from, info.width, info.height);
        this.arts.set(!!sun, { art: press.texture(from)!, stone: fan || rim ? null : press.texture(stoneUnder(art, info)), back: bare(art, info) });
      }
      const canvas = document.createElement("canvas");
      canvas.className = "bent";
      Object.assign(canvas.style, { left: `${parseFloat(from.style.left) + this.frame.left}px`, top: `${parseFloat(from.style.top) + this.frame.top}px`, width: `${this.frame.width}px`, height: `${this.frame.height}px` });
      from.after(canvas);
      this.copies.push({ from, sun, to: canvas });
    }
    this.dots = Math.min(3, Math.max(0.5, (this.copies[0].to.getBoundingClientRect().width / this.frame.width) * devicePixelRatio));
  }

  /** Whether the note still lies there. */
  get lies() {
    return this.top.isConnected && this.top.style.visibility !== "hidden" && this.top.style.opacity !== "0";
  }

  hold(u: number, v: number) {
    const [x, y] = this.hand, moved = this.held ? Math.hypot((u - x.goal) * this.box[0], (v - y.goal) * this.box[1]) : 14;
    if (!this.held) {
      [x.at, y.at, x.speed, y.speed] = [u, v, 0, 0];
      this.band.at = u < 0.5 ? -0.3 : 1.3; // The light comes in from the edge.
    }
    const comes = !this.held;
    this.held = true;
    [x.goal, y.goal, this.glow.goal, this.band.goal] = [u, v, 1, u];
    if (isStill() || document.querySelector(".at-rest")) return; // Only the light.
    if (comes) this.late = this.sheets.map((sheet, i, { length }) => ({ after: (length - 1 - i) * LATER, sheet, goal: 1 })); // The uppermost goes first.
    this.energy = Math.min(1, this.energy + moved / 90);
    this.fold.goal = 0.55 + 0.45 * Math.abs(u - 0.5) * 2;
    const drawer = !!this.info.sheet.rim, near = (v < 0.5 || drawer ? 0 : 2) + (u < 0.5 ? 0 : 1);
    const far = Math.hypot((near & 1 ? 1 - u : u) * 1.5, near > 1 ? 1 - v : v * (drawer ? 0.5 : 1));
    this.curls.forEach((one, i) => (one.goal = i === near ? Math.max(0.3, 1.12 - 0.8 * far) * (i === 1 ? this.room : 1) : 0));
  }

  let() {
    this.held = false;
    this.late = this.sheets.map((sheet, i) => ({ after: i * LATER, sheet, goal: 0 })); // And comes down last.
    for (const one of [...this.curls, this.fold, this.glow]) one.goal = 0;
  }

  /** False once it lies flat again and nobody holds it. */
  step(dt: number): boolean {
    this.late = this.late.filter((one) => {
      one.after -= dt;
      if (one.after <= 0) one.sheet.goal = one.goal;
      return one.after > 0;
    });
    const all = [...this.curls, ...this.sheets, ...this.hand, this.fold, this.glow, this.band];
    const shines = this.copies.map(({ sun }) => (!sun || sun.classList.contains("here") ? 1 : 0)).join("");
    if (!this.late.length && this.energy < 0.01 && shines === this.shines && all.every((one) => one.rests)) return this.held;
    this.shines = shines; // The light of the window lies in one of three places. Only that one is drawn.
    inSteps(dt, (each) => all.forEach((one) => one.step(each)));
    this.energy *= Math.exp(-2.2 * dt);
    this.time += dt;
    this.paint();
    return true;
  }

  private paint() {
    const { gl, canvas, paper, shadow, ground } = this.press, { sheet: kind, lies, width, height } = this.info, { frame } = this;
    const w = Math.round(frame.width * this.dots), h = Math.round(frame.height * this.dots);
    if (canvas.width !== w || canvas.height !== h) [canvas.width, canvas.height] = [w, h];
    gl.viewport(0, 0, w, h);
    const many = this.sheets.length, here = many ? Math.min(1, Math.max(0, Math.max(...this.sheets.map((one) => one.at), ...this.curls.map((one) => one.at * 3)) * 14, this.glow.at * 4)) : 1;
    for (const [sun, { art, stone, back }] of this.arts) {
      const seen = this.copies.filter((copy, i) => !!copy.sun === sun && (this.shines[i] === "1" || !copy.to.dataset.drawn));
      if (!seen.length) continue;
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.activeTexture(gl.TEXTURE2);
      gl.bindTexture(gl.TEXTURE_2D, stone);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, this.mask);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, art);
      const use = ({ program, at }: Press["paper"], on: number[], top: number, lift: number, turn: number, aside: number, next = 0, plain = 0) => {
        gl.useProgram(program);
        gl.uniform1i(at("mask"), 1);
        gl.uniformMatrix3fv(at("lies"), false, on);
        gl.uniform2f(at("box"), ...this.box);
        gl.uniform2f(at("size"), frame.width, frame.height);
        gl.uniform2f(at("corner"), -frame.left, -frame.top);
        gl.uniform2f(at("pic"), width, height);
        gl.uniform2f(at("hand"), this.hand[0].at, this.hand[1].at);
        gl.uniform2f(at("falls"), sun ? 0.5 : 0.14, sun ? 0.62 : 0.26);
        gl.uniform4fv(at("curls"), this.curls.map((one) => one.at * top));
        gl.uniform3f(at("fan"), lift, turn, aside);
        gl.uniform1f(at("fold"), this.fold.at * top);
        gl.uniform1f(at("rim"), kind.rim ? 1 : 0);
        gl.uniform1f(at("sun"), sun ? 1 : 0);
        gl.uniform1f(at("here"), here);
        gl.uniform1f(at("plain"), plain);
        gl.uniform1f(at("next"), next);
        gl.uniform3fv(at("back"), back);
        gl.uniform4f(at("ring"), 1.5 * this.energy * top, this.time * 9, 0, 0);
        gl.uniform2f(at("gleam"), this.band.at, this.glow.at * (sun ? 0.16 : kind.rim ? 0.16 : 0.34) * top);
      };
      if (!many) {
        use(ground, lies, 0, 0, 0, 0);
        gl.uniform1i(ground.at("stone"), 2);
        const felt = kind.felt ? [5, 8, 5].map((one) => one / 255) : [0, 0, 0];
        gl.uniform4f(ground.at("felt"), felt[0], felt[1], felt[2], kind.felt ? 1 : 0);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        if (kind.under) {
          use(paper, laid(kind.under), 0, 0, 0, 0, 1, kind.plain ? 1 : 0);
          gl.drawArrays(gl.TRIANGLES, 0, CELLS);
        }
      }
      for (let i = 0; i < Math.max(1, many); i++) {
        const much = many ? this.sheets[i].at : 0, top = many ? [0.3, 0.5, 1][i] : 1;
        // They come apart by a finger's width, like cards in a hand: the lowest turns the furthest.
        const how = [top, much * [6, 9, 12][i], much * [-0.17, -0.09, -0.01][i], much * [17, 5, -8][i]].map((one) => one || 0) as [number, number, number, number];
        for (const one of [shadow, paper]) {
          use(one, lies, ...how);
          gl.drawArrays(gl.TRIANGLES, 0, CELLS);
        }
      }
      for (const copy of seen) {
        copy.to.dataset.drawn = "";
        if (copy.to.width !== w || copy.to.height !== h) [copy.to.width, copy.to.height] = [w, h];
        const g = copy.to.getContext("2d")!;
        g.globalCompositeOperation = "copy";
        g.drawImage(canvas, 0, 0);
        if (!many && !kind.rim) copy.from.dataset.bent = ""; // The drawer stays.
      }
    }
  }

  dispose() {
    for (const { from, to } of this.copies) {
      delete from.dataset.bent;
      to.remove();
    }
    for (const { art, stone } of this.arts.values()) for (const one of [art, stone]) this.press.gl.deleteTexture(one);
    this.press.gl.deleteTexture(this.mask);
  }
}

export type Bender = { over: (x: number, y: number) => void; leave: () => void; dispose: () => void };

/** The notes of one layer. `x` and `y` are places in the hall's picture. */
export function bender(layer: Element): Bender {
  const papers = new Map<string, Paper>();
  let held: Paper | null = null, frame = 0, last = 0;
  const run = (now: number) => {
    const dt = Math.min(0.04, last ? (now - last) / 1000 : 0.016);
    last = now;
    const lost = shared?.gl.isContextLost(); // Then the notes lie there as they did.
    for (const [key, one] of papers) if (lost || !one.lies || !one.step(dt)) {
      one.dispose();
      papers.delete(key);
      if (held === one) held = null;
    }
    frame = papers.size ? requestAnimationFrame(run) : 0;
    if (!frame) last = 0;
  };
  const leave = () => {
    held?.let();
    held = null;
  };
  return {
    over(x, y) {
      const all = [...layer.querySelectorAll<Shown>("[data-paper]")].filter((one) => !one.closest(".sun") && one.style.visibility !== "hidden" && one.style.opacity !== "0" && ready(one)).reverse();
      for (const one of all) {
        if (!one.dataset.bent && one.getAnimations().some(({ playState }) => playState === "running")) return leave(); // It is being dealt.
        const info = know(one, layer), [u, v] = flat(info.lies, x - parseFloat(one.style.left), y - parseFloat(one.style.top));
        if (u < 0 || v < 0 || u > 1 || v > 1) continue;
        const key = one.dataset.paper!, on = thePress();
        if (!on) return;
        if (held && held.key !== key) leave();
        if (!papers.has(key)) papers.set(key, new Paper(on, one, layer, info));
        held = papers.get(key)!;
        held.hold(u, v);
        if (!frame) frame = requestAnimationFrame(run);
        return;
      }
      leave();
    },
    leave,
    dispose() {
      cancelAnimationFrame(frame);
      frame = 0;
      for (const one of papers.values()) one.dispose();
      papers.clear();
      held = null;
    },
  };
}
