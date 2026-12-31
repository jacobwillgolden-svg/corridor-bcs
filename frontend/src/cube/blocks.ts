import * as T from 'three';
import { addKiln, kiln } from '../hero/kiln';
import { gust, swell } from '../hero/wind';
import { addPages, pagesTexture } from './block';
import { paperBlock } from './shape';

const axes = [new T.Vector3(1, 0, 0), new T.Vector3(0, 1, 0), new T.Vector3(0, 0, 1)];
const moves = [
  { axis: 0, layer: 1, sign: 1 },
  { axis: 2, layer: -1, sign: -1 },
  { axis: 0, layer: -1, sign: -1 },
  { axis: 1, layer: 0, sign: 1 },
  { axis: 1, layer: 1, sign: -1 },
];
const clamp = (v: number) => Math.max(0, Math.min(1, v));
const smooth = (v: number) => { v = clamp(v); return v * v * (3 - 2 * v); };
function turn(v: number) {
  v = clamp(v);
  return smooth(v) + 0.025 * Math.sin(Math.PI * v) ** 2 * Math.sin(2 * Math.PI * v - Math.PI);
}

// A block under the hand comes out of the cube and tips towards it, and the ones beside it on that side follow weaker.
const OUT = .34, TIP = .42, PULL = 105, LOSS = 10.5;

export function createBlocks(scene: T.Scene) {
  const map = pagesTexture();
  const geometry = paperBlock().clone();
  const p = new T.Vector3();
  const plus = new Float32Array(26 * 3), minus = new Float32Array(26 * 3), core3 = new Float32Array(26 * 3);
  const material = new T.MeshStandardMaterial({ map, color: 0xe8e9e2, roughness: .96 });
  const glow = kiln();
  addKiln(material, glow, true);
  // Every block has the same page on the same face, so once solved each side of the cube is one page nine times over.
  addPages(material);
  const mesh = new T.InstancedMesh(geometry, material, 26);
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  const group = new T.Group();
  group.position.y = 1.2;
  group.rotation.set(-.055, -.15, -.055);
  group.add(mesh);
  scene.add(group);
  // `away` is how far a block starts from its place, as a share of its way to the middle, and `home` when it is back.
  const blocks: { states: { position: T.Vector3; rotation: T.Quaternion }[]; away: number; home: number; phase: number }[] = [];
  for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) for (let x = -1; x <= 1; x++) {
    if (!x && !y && !z) continue;
    const position = new T.Vector3(x, y, z);
    const rotation = new T.Quaternion();
    const states = [{ position: position.clone(), rotation: rotation.clone() }];
    for (const move of moves) {
      if (Math.round(position.getComponent(move.axis)) === move.layer) {
        const q = new T.Quaternion().setFromAxisAngle(axes[move.axis], move.sign * Math.PI / 2);
        position.applyQuaternion(q).round();
        rotation.premultiply(q);
      }
      states.push({ position: position.clone(), rotation: rotation.clone() });
    }
    const i = blocks.length;
    for (let a = 0; a < 3; a++) {
      plus[3 * i + a] = Number(states[0].position.getComponent(a) < 1);
      minus[3 * i + a] = Number(states[0].position.getComponent(a) > -1);
      core3[3 * i + a] = -states[0].position.getComponent(a);
    }
    const top = position.y === 1;
    blocks.push({
      states,
      away: top ? .42 + .75 * Math.abs(Math.sin(i * 8.7)) : .05 * Math.abs(Math.sin(i * 5.1)),
      home: top ? .2 + (i % 5) * .15 : .5,
      phase: i * 1.79,
    });
    mesh.setColorAt(i, new T.Color().setScalar(.83 + .17 * Math.abs(Math.sin(i * 7.3))));
  }
  geometry.setAttribute('aKilnPlus', new T.InstancedBufferAttribute(plus, 3));
  geometry.setAttribute('aKilnMinus', new T.InstancedBufferAttribute(minus, 3));
  geometry.setAttribute('aKilnCore', new T.InstancedBufferAttribute(core3, 3));


  const warm = new T.InstancedBufferAttribute(new Float32Array(26), 1).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute('aKilnWarm', warm);
  // How far each block is out of its place and tipped, and how fast that changes: three numbers to each.
  const moved = blocks.map(() => ({ out: new T.Vector3(), outGoes: new T.Vector3(), tip: new T.Vector3(), tipGoes: new T.Vector3(), warm: 0, at: new T.Vector3() }));
  const side = new T.Vector3(), tips = new T.Vector3(), to = new T.Vector3(), back = new T.Matrix4(), box = new T.Box3(new T.Vector3(-.5, -.5, -.5), new T.Vector3(.5, .5, .5));
  const ray = new T.Ray(), own = new T.Ray(), hit = new T.Vector3(), axis = new T.Vector3();
  let ran = 0, held = -1, was = -1;

  /** Which block the hand is on, and from which side: `side` points out of it there, `tips` is what it tips round. */
  function find(from: T.Ray | null) {
    held = -1;
    if (!from) return;
    ray.copy(from).applyMatrix4(back.copy(group.matrixWorld).invert());
    let nearest = Infinity;
    for (let i = 0; i < blocks.length; i++) {
      mesh.getMatrixAt(i, matrix);
      if (!own.copy(ray).applyMatrix4(back.copy(matrix).invert()).intersectBox(box, hit)) continue;
      const a = Math.abs(hit.x), b = Math.abs(hit.y), c = Math.abs(hit.z);
      axis.set(Number(a >= b && a >= c) * Math.sign(hit.x), Number(b > a && b >= c) * Math.sign(hit.y), Number(c > a && c > b) * Math.sign(hit.z));
      hit.applyMatrix4(matrix);
      const far = hit.distanceTo(ray.origin);
      if (far >= nearest) continue;
      nearest = far;
      held = i;
      side.copy(axis).transformDirection(matrix);
      tips.crossVectors(hit.sub(p.setFromMatrixPosition(matrix)), side).multiplyScalar(-TIP);
    }
  }

  const matrix = new T.Matrix4(), q = new T.Quaternion(), partial = new T.Quaternion(), tipped = new T.Quaternion();
  const scale = new T.Vector3();
  return {
    /** `hand` is the line from the eye through the cursor or the finger, if there is one. Says whether any block has moved. */
    update(progress: number, time: number, dt: number, hand: T.Ray | null) {
      const stage = clamp((progress - .08) / .8) * 5;
      const step = Math.min(4, Math.floor(stage));
      const state = 5 - step;
      const move = moves[state - 1];
      const angle = -move.sign * Math.PI / 2 * turn(stage - step);
      const closing = smooth((progress - .88) / .12);
      const spacing = T.MathUtils.lerp(1.045, .997, closing) + .085 * (1 - smooth(progress / .88));
      // As the last block closes, the light runs once through every joint, and they stay lit.
      ran = progress > .985 ? Math.min(1, ran + dt / 1.5) : progress < .9 ? 0 : ran;
      glow.run.value = ran > 0 && ran < 1 ? -3.4 + 6.8 * ran : -9;
      glow.power.value = 1 + .9 * Math.sin(Math.PI * closing) + .55 * smooth(ran * 1.4 - .3);
      find(hand);
      let moving = progress !== was || progress < .9; // In the air they never rest.
      was = progress;
      partial.setFromAxisAngle(axes[move.axis], angle);
      scale.setScalar(.982);
      for (let i = 0; i < blocks.length; i++) {
        const block = blocks[i], start = block.states[state];
        p.copy(start.position);
        q.copy(start.rotation);
        if (Math.round(p.getComponent(move.axis)) === move.layer) {
          p.applyQuaternion(partial);
          q.premultiply(partial);
        }
        if (progress < .08 && (start.position.y === 0 || start.position.y === 1)) {
          const initial = moves[start.position.y === 1 ? 4 : 3];
          const offset = -initial.sign * .58 * (1 - smooth(progress / .08));
          partial.setFromAxisAngle(axes[1], offset);
          p.applyQuaternion(partial);
          q.premultiply(partial);
          partial.setFromAxisAngle(axes[move.axis], angle);
        }
        // Straight out from the middle, and the whole upper half stretched alike: so no block ever passes through another.
        const out = block.away * (1 - smooth((progress - block.home + .2) / .2)) * (.2 + .8 * smooth((p.y + 1) / 2));
        const wind = out * (gust(p.x, p.z, time) + swell(p.x, time) * .3);
        p.multiplyScalar(spacing + out * (1 + .05 * Math.sin(time * 1.3 + block.phase)) + .05 * Math.max(0, wind));
        if (p.y > .55) p.y += (p.y - .55) * .5 * (1 - smooth(progress / .7));
        if (out > .01) {
          const tumble = Math.min(.5, out * .35);
          partial.setFromAxisAngle(axes[i % 3], tumble * Math.sin(block.phase + time * .3));
          q.premultiply(partial);
          partial.setFromAxisAngle(axes[move.axis], angle);
        }
        const own = moved[i];
        const beside = held < 0 ? 9 : own.at.distanceTo(moved[held].at), level = held < 0 ? 9 : Math.abs(to.subVectors(own.at, moved[held].at).dot(side));
        const share = i === held ? 1 : level < .4 && beside < 1.3 ? .3 : level < .4 && beside < 1.75 ? .12 : 0;
        for (let left = dt; left > 0; left -= 1 / 120) { // In short steps, or a slow frame would throw a block out.
          const step = Math.min(left, 1 / 120);
          own.outGoes.addScaledVector(to.copy(side).multiplyScalar(OUT * share).sub(own.out), PULL * step).multiplyScalar(Math.exp(-LOSS * step));
          own.out.addScaledVector(own.outGoes, step);
          own.tipGoes.addScaledVector(to.copy(tips).multiplyScalar(share).sub(own.tip), PULL * step).multiplyScalar(Math.exp(-LOSS * step));
          own.tip.addScaledVector(own.tipGoes, step);
        }
        own.warm += (share * 1.15 - own.warm) * (1 - Math.exp(-dt * 9));
        warm.setX(i, own.warm);
        moving ||= own.outGoes.lengthSq() + own.tipGoes.lengthSq() > 1e-6;
        own.at.copy(p);
        p.add(own.out);
        const angleOut = own.tip.length();
        if (angleOut > 1e-4) q.premultiply(tipped.setFromAxisAngle(to.copy(own.tip).divideScalar(angleOut), angleOut));
        matrix.compose(p, q, scale);
        mesh.setMatrixAt(i, matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
      warm.needsUpdate = true;
      return moving;
    },
    dispose() { mesh.dispose(); geometry.dispose(); material.dispose(); map.dispose(); },
  };
}

