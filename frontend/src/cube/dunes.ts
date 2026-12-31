import * as T from 'three';
import { canvasTexture, rng } from '../hero/paper';

const REACH = 27;

export function duneHeight(x: number, z: number) {
  const phase = z * .84 + .35 * x + .8 * Math.sin(x * .38) + .25 * Math.sin(z * .5);
  const ridge = Math.pow(.5 + .5 * Math.cos(phase), 1.7);
  const envelope = .6 + .5 * Math.sin(x * .53 + z * .18) ** 2;
  const under = 1 - .8 * Math.exp(-(x * x + z * z) / 3.6); // The cube's own weight.
  return -.4 + under * (ridge * envelope + .22 * Math.sin(x * .94 - z * .31) + .16);
}

/** Paper shreds, lying on dunes: thick near the camera, and darker the deeper they lie in the pile.
 *  `pause` lets the page breathe, and says whether this is still wanted. */
export async function createDunes(scene: T.Scene, eye: T.Vector3, phone: boolean, pause: () => Promise<boolean>) {
  const random = rng(3847);
  const texture = canvasTexture(1024, 1024, (ctx) => {
    ctx.fillStyle = '#3a3529';
    ctx.fillRect(0, 0, 1024, 1024);
    for (let i = 0; i < 26000; i++) {
      const deep = i / 26000; // Later ones lie on top, and catch more light.
      const c = Math.floor(45 + 150 * deep * (.55 + .45 * random()));
      ctx.setTransform(1, 0, 0, 1, random() * 1024, random() * 1024);
      ctx.rotate((random() - .5) * 2.4);
      ctx.fillStyle = `rgba(22, 16, 8, .5)`;
      ctx.fillRect(2, 2, 2 + random() * 4, 10 + random() * 34);
      ctx.fillStyle = `rgb(${c}, ${c + 2}, ${c})`;
      ctx.fillRect(0, 0, 2 + random() * 4, 10 + random() * 34);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  });
  texture.wrapS = texture.wrapT = T.RepeatWrapping;
  texture.repeat.set(11, 11);
  await pause();
  const bedGeometry = new T.PlaneGeometry(46, 46, 200, 200);
  bedGeometry.rotateX(-Math.PI / 2);
  const pos = bedGeometry.attributes.position;
  for (let i = 0; i < pos.count; i++) pos.setY(i, duneHeight(pos.getX(i), pos.getZ(i)));
  bedGeometry.computeVertexNormals();
  const bedMaterial = new T.MeshStandardMaterial({ map: texture, color: 0xd6d7d2, roughness: 1 });
  const bed = new T.Mesh(bedGeometry, bedMaterial);
  bed.receiveShadow = bed.castShadow = true;
  scene.add(bed);

  await pause();
  // A shred is a strip with a fold across it, so that its two halves take the light differently.
  const shred = new T.BufferGeometry();
  shred.setAttribute('position', new T.Float32BufferAttribute([-.5, 0, -.5, .5, 0, -.5, -.5, .14, 0, .5, .14, 0, -.5, 0, .5, .5, 0, .5], 3));
  shred.setIndex([0, 2, 1, 1, 2, 3, 2, 4, 3, 3, 4, 5]);
  shred.computeVertexNormals();
  const material = new T.MeshStandardMaterial({ color: 0xecece8, roughness: 1, side: T.DoubleSide });
  const count = phone ? 22000 : 56000;
  const shreds = new T.InstancedMesh(shred, material, count);
  shreds.receiveShadow = true;
  const dummy = new T.Object3D(), normal = new T.Vector3(), up = new T.Vector3(0, 1, 0);
  const spin = new T.Quaternion(), color = new T.Color();
  const ahead = Math.atan2(-eye.x, -eye.z);
  for (let i = 0; i < count; i++) {
    if (i % 9000 === 8999 && !(await pause())) break;
    const far = 3.5 + (REACH - 3.5) * random() ** 1.7;
    const way = ahead + (random() - .5) * 1.75;
    const x = eye.x + Math.sin(way) * far, z = eye.z + Math.cos(way) * far;
    const dx = (duneHeight(x + .05, z) - duneHeight(x - .05, z)) / .1;
    const dz = (duneHeight(x, z + .05) - duneHeight(x, z - .05)) / .1;
    const lies = random();
    const size = .8 + far * .045;
    normal.set(-dx, 1, -dz).normalize();
    dummy.position.set(x, duneHeight(x, z) + lies * .075, z);
    dummy.quaternion.setFromUnitVectors(up, normal);
    spin.setFromAxisAngle(up, Math.atan2(dx, dz) + (random() - .5) * 2.2);
    dummy.quaternion.multiply(spin);
    dummy.rotateX((random() - .5) * .9 * lies);
    dummy.rotateZ((random() - .5) * 1.1);
    dummy.scale.set((.016 + random() * .03) * size, .3, (.09 + random() ** 2 * .3) * size);
    dummy.updateMatrix();
    shreds.setMatrixAt(i, dummy.matrix);
    const light = .2 + .8 * lies ** 1.3 * (.6 + .4 * random());
    shreds.setColorAt(i, color.setRGB(light, light, light * .985));
  }
  scene.add(shreds);
  return () => {
    bedGeometry.dispose();
    bedMaterial.dispose();
    texture.dispose();
    shreds.dispose();
    shred.dispose();
    material.dispose();
  };
}
