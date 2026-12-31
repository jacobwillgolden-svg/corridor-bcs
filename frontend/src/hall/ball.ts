/** Turns the globe on the counter. The camera never moves, so each pixel of the ball keeps its latitude; only its longitude changes, by the
 *  same amount for all. That is worked out once, and a turn is then a look into the map. The light and the varnish are pictures of the same ball. */

export type Ball = {
  /** Its middle and radius, the camera and the axis, from the scene; `box` is its place in the picture of 1920 x 1080. */
  middle: [number, number, number]; radius: number; eye: [number, number, number];
  right: [number, number, number]; up: [number, number, number]; ahead: [number, number, number];
  focus: number; centre: [number, number];
  north: [number, number, number]; front: [number, number, number]; // The axis, and where longitude 0 looks before it is turned.
  box: [left: number, top: number, width: number, height: number];
};
type V = [number, number, number];
const dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

export function globe(canvas: HTMLCanvasElement, ball: Ball, map: ImageData, light: ImageData, shine: ImageData) {
  const { width, height } = light, [left, top, wide] = ball.box, step = wide / width;
  Object.assign(canvas, { width, height });
  const to = canvas.getContext("2d")!, out = to.createImageData(width, height), many = width * height;
  const across = new Float32Array(many), down = new Float32Array(many), east = cross(ball.north, ball.front);
  const away = ball.eye.map((v, i) => v - ball.middle[i]) as V;
  for (let n = 0; n < many; n++) {
    const x = (left + ((n % width) + 0.5) * step - ball.centre[0]) / ball.focus, y = -(top + (Math.floor(n / width) + 0.5) * step - ball.centre[1]) / ball.focus;
    const ray = [0, 1, 2].map((i) => ball.ahead[i] + ball.right[i] * x + ball.up[i] * y) as V;
    const a = dot(ray, ray), b = dot(ray, away), c = dot(away, away) - ball.radius ** 2, root = Math.sqrt(Math.max(0, b * b - a * c)), t = (-b - root) / a;
    const at = away.map((v, i) => (v + ray[i] * t) / ball.radius) as V; // At the rim, the nearest point of the ball.
    across[n] = Math.atan2(dot(at, east), dot(at, ball.front)) / (2 * Math.PI);
    down[n] = Math.acos(Math.max(-1, Math.min(1, dot(at, ball.north) / Math.hypot(...at)))) / Math.PI;
  }
  const { data: land, width: w, height: h } = map;
  let facing = 0;
  const turnTo = (longitude: number) => {
    const turned = (((longitude / 360) % 1) + 1) % 1 + 0.5;
    facing = longitude;
    for (let n = 0, k = 0; n < many; n++, k += 4) {
      const alpha = light.data[k + 3];
      if (!alpha) continue;
      const u = ((across[n] + turned) % 1) * w - 0.5 + w, v = Math.max(0, Math.min(h - 1.001, down[n] * h - 0.5)), i = Math.floor(u), j = Math.floor(v), f = u - i, g = v - j;
      const p = (j * w + (i % w)) * 4, q = (j * w + ((i + 1) % w)) * 4, line = w * 4;
      for (let c = 0; c < 3; c++) {
        const colour = (land[p + c] * (1 - f) + land[q + c] * f) * (1 - g) + (land[p + line + c] * (1 - f) + land[q + line + c] * f) * g;
        out.data[k + c] = (colour * light.data[k + c]) / 255 + shine.data[k + c];
      }
      out.data[k + 3] = alpha;
    }
    to.putImageData(out, 0, 0);
  };
  /** Where a place on the map is in the picture, when the globe is turned to `longitude`. */
  const seen = (longitudeOf: number, latitude: number, longitude: number): [x: number, y: number] => {
    const a = ((longitudeOf - longitude) * Math.PI) / 180, b = (latitude * Math.PI) / 180;
    const from = ball.middle.map((v, i) => v + ball.radius * ((ball.front[i] * Math.cos(a) + east[i] * Math.sin(a)) * Math.cos(b) + ball.north[i] * Math.sin(b)) - ball.eye[i]) as V;
    const deep = dot(from, ball.ahead);
    return [ball.centre[0] + (ball.focus * dot(from, ball.right)) / deep, ball.centre[1] - (ball.focus * dot(from, ball.up)) / deep];
  };
  /** What lies there in the picture, as the globe is turned now: degrees east and north, or null beside it. */
  const where = (x: number, y: number): [east: number, north: number] | null => {
    const column = Math.floor((x - left) / step), n = Math.floor((y - top) / step) * width + column;
    if (column < 0 || column >= width || !(light.data[n * 4 + 3] > 127)) return null;
    return [((((across[n] * 360 + facing + 180) % 360) + 360) % 360) - 180, 90 - down[n] * 180];
  };
  return { turnTo, seen, where };
}
