/**
 * Makes the small file that the paper block is drawn from, out of the big model Blender made:
 *
 *     node tools/models.ts
 *
 * It needs the frontend's packages (npm ci), and the git history: the big model isn't in the tree any more, so it is
 * read from the commit it came with. At the end the small file is read back as the page reads it, and what comes out is
 * compared with the big model.
 */
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { brotliCompressSync } from "node:zlib";
import { MeshoptDecoder } from "../frontend/node_modules/three/examples/jsm/libs/meshopt_decoder.module.js";
import { paperBlock, shapeBlock } from "../frontend/src/cube/shape.ts";

const ROOT = join(import.meta.dirname, "..");
const COMMIT = "5a8abfc";
type Point = [number, number, number];
type Triangles = { at: Point[]; index: number[]; page?: ArrayLike<number> };

const big = (path: string) => execFileSync("git", ["show", `${COMMIT}:${path}`], { cwd: ROOT, maxBuffer: 1 << 24 });

/** The meshes of a GLB by name: their points and triangles, and where on its pages a point of the block lies. */
async function meshes(file: Buffer): Promise<Map<string, Triangles>> {
  const length = file.readUInt32LE(12);
  const gltf = JSON.parse(file.toString("utf8", 20, 20 + length));
  const data = file.subarray(28 + length);
  await MeshoptDecoder.ready;
  const read = (accessor: number) => {
    const { bufferView, count, componentType, type } = gltf.accessors[accessor];
    const { byteOffset = 0, byteLength, extensions } = gltf.bufferViews[bufferView];
    const packed = extensions?.EXT_meshopt_compression;
    let bytes = Uint8Array.from(data.subarray(byteOffset, byteOffset + byteLength));
    if (packed) {
      const source = Uint8Array.from(data.subarray(packed.byteOffset, packed.byteOffset + packed.byteLength));
      bytes = new Uint8Array(packed.count * packed.byteStride);
      MeshoptDecoder.decodeGltfBuffer(bytes, packed.count, packed.byteStride, source, packed.mode, packed.filter);
    }
    return componentType === 5126 ? new Float32Array(bytes.buffer, 0, count * Number(type.slice(3))) : new Uint16Array(bytes.buffer, 0, count);
  };
  const found = new Map<string, Triangles>();
  for (const { name, mesh } of gltf.nodes) {
    if (mesh === undefined) continue;
    const { attributes, indices } = gltf.meshes[mesh].primitives[0];
    const flat = read(attributes.POSITION);
    const at = Array.from({ length: flat.length / 3 }, (_, i) => [flat[i * 3], flat[i * 3 + 1], flat[i * 3 + 2]] as Point);
    found.set(name, { at, index: [...read(indices)], page: "TEXCOORD_0" in attributes ? read(attributes.TEXCOORD_0) : undefined });
  }
  return found;
}

const apart = (a: number[], b: number[]) => Math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2);
/** How far in each point of the paper block is worn. The page's own code shapes a block that isn't, and one that is worn evenly. */
function wear({ at, page }: Triangles) {
  const step = 0.00002;
  const name = (x: number, y: number) => `${x.toFixed(4)} ${y.toFixed(4)}`;
  const old = new Map(at.map((p, i) => [name(page![i * 2], page![i * 2 + 1]), p]));
  const [whole, even] = [0, 1].map((one) => shapeBlock(0.001, at.map(() => one)).attributes);
  const worn = new Map<string, number>();
  for (let i = 0; i < whole.position.count; i++) {
    const p = [0, 1, 2].map((k) => whole.position.array[i * 3 + k]);
    const inward = p.map((one, k) => (even.position.array[i * 3 + k] - one) / 0.001);
    const real = old.get(name(whole.uv.getX(i), whole.uv.getY(i)))!;
    worn.set(p.join(), p.reduce((sum, one, k) => sum + (real[k] - one) * inward[k], 0));
  }
  return { step, worn: Array.from(worn.values(), (one) => Math.round(one / step)) };
}

function save(path: string, content: object) {
  const text = JSON.stringify(content);
  writeFileSync(join(ROOT, path), text);
  console.log(`${path}: ${Buffer.byteLength(text)} bytes, ${brotliCompressSync(text).length} on the way to a visitor`);
}

const block = (await meshes(big("frontend/src/cube/block.glb"))).get("Block")!;

const make = () => save("frontend/src/cube/block.json", wear(block));

/** What the page works out from the small file, against the big model. */
async function check() {
  const say = (what: string, off: number, most: number) => {
    console.log(`${what}: ${off ? `off by ${off.toExponential(1)} at most` : "the same to the last bit"}`);
    if (off > most) throw new Error(`${what} came out wrong.`);
  };
  const pointsIn = (at: ArrayLike<number>) => Array.from({ length: at.length / 3 }, (_, i) => [at[i * 3], at[i * 3 + 1], at[i * 3 + 2]]);

  const { position, uv } = paperBlock().attributes;
  const spot = (x: number, y: number) => `${x.toFixed(4)} ${y.toFixed(4)}`;
  const old = new Map(block.at.map((p, i) => [spot(block.page![i * 2], block.page![i * 2 + 1]), p]));
  say("The paper block", Math.max(...pointsIn(position.array).map((p, i) => apart(p, old.get(spot(uv.getX(i), uv.getY(i))) ?? [9, 9, 9]))), 2e-5);
}

if (process.argv[2] === "check") await check();
else {
  make();
  execFileSync(process.execPath, [import.meta.filename, "check"], { stdio: "inherit" }); // By itself, as the page's code reads its file when it starts.
}
