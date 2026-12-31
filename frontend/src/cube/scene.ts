import * as T from 'three';
import { createBlocks } from './blocks';
import { createDunes } from './dunes';
import { createDust } from './dust';
import { LIGHT } from '../light';

export type Cube = { progress(value: number): void; dispose(): void };

export function createCube(canvas: HTMLCanvasElement): Cube {
  const sky = new T.Color('#0a0d0c');
  const phone = matchMedia('(max-width: 700px)').matches;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const fine = matchMedia('(pointer: fine)');
  const narrow = matchMedia('(max-width: 899px)'); // The words stand under the cube, not beside it (App.css).
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setClearColor(sky);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false; // Only when a block has moved.
  const scene = new T.Scene();
  scene.fog = new T.FogExp2(sky, .05);
  const camera = new T.PerspectiveCamera(39, 1, .1, 90);
  const target = new T.Vector3();
  const key = new T.DirectionalLight(0xf4f4ee, 3.1);
  key.position.set(-8, 6.4, 3.4);
  key.castShadow = true;
  key.shadow.mapSize.set(phone ? 1024 : 2048, phone ? 1024 : 2048);
  key.shadow.camera.left = key.shadow.camera.bottom = -7;
  key.shadow.camera.right = key.shadow.camera.top = 7;
  key.shadow.camera.near = .5;
  key.shadow.camera.far = 24;
  key.shadow.normalBias = .035;
  key.shadow.bias = -.0003;
  scene.add(key, new T.HemisphereLight(0xa9b3aa, 0x101512, .62));
  // Paler than the joints, or paper would look like grass in it.
  const falls = new T.Color().setRGB(LIGHT.glow[0], LIGHT.glow[1], LIGHT.glow[2], T.SRGBColorSpace).lerp(new T.Color(0xffffff), .3);
  const lights = [6, 5, 4.5].map((far) => new T.PointLight(falls, 1, far));
  lights[0].position.set(0, 1.3, 0);
  lights[1].position.set(0, 3, 0);
  lights[2].position.set(.9, .1, .9);
  scene.add(...lights);
  let blocks: ReturnType<typeof createBlocks> | undefined, dust: ReturnType<typeof createDust> | undefined, disposeDunes: (() => void) | undefined;

  const fadeGeometry = new T.PlaneGeometry(2, 2);
  const fadeMaterial = new T.ShaderMaterial({
    uniforms: { sky: { value: sky }, mobile: { value: 0 } },
    vertexShader: 'varying vec2 vUv; void main(){vUv=uv; gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader: `
      varying vec2 vUv;
      uniform vec3 sky;
      uniform float mobile;
      void main() {
        float left = smoothstep(0., mix(.48,.07,mobile), vUv.x);
        float right = smoothstep(0., .09, 1.-vUv.x);
        float bottom = smoothstep(mix(0.,.14,mobile), mix(.15,.46,mobile), vUv.y);
        float top = smoothstep(0., .09, 1.-vUv.y);
        gl_FragColor = vec4(sky, 1.-left*right*bottom*top);
        #include <colorspace_fragment>
      }
    `,
    transparent: true, depthTest: false, depthWrite: false, toneMapped: false,
  });
  const fade = new T.Mesh(fadeGeometry, fadeMaterial);
  fade.frustumCulled = false;
  fade.renderOrder = 100;
  scene.add(fade);

  let desired = 0, current = 0, time = 0, pointerX = 0, pointerY = 0, leanX = 0, leanY = 0;
  let width = 1, height = 1, ratio = Math.min(devicePixelRatio || 1, phone ? 1.5 : 2);
  const raycaster = new T.Raycaster(), at = new T.Vector2();
  let hand: { x: number; y: number } | null = null; // Where the cursor or the finger is in the window.
  let frame = 0, previous = 0, slow = 0, late = 0, visible = true, lost = false, disposed = false, ready = false;
  const canDraw = () => ready && visible && !document.hidden && !lost && !disposed;

  function resize() {
    width = Math.max(1, canvas.clientWidth);
    height = Math.max(1, canvas.clientHeight);
    const aspect = width / height, tall = narrow.matches || aspect < .9;
    const maxRatio = 1.5;
    ratio = Math.min(ratio, maxRatio);
    renderer.setPixelRatio(ratio);
    renderer.setSize(width, height, false);
    camera.aspect = aspect;
    // Alone in its space, the cube and the blocks in the air just fit, whichever of the two sides is short.
    camera.fov = tall ? T.MathUtils.radToDeg(2 * Math.atan(Math.min(1, Math.max(.39, .343 / aspect)))) : 39;
    camera.setViewOffset(width, height, tall ? 0 : -width * .215, tall ? height * (narrow.matches ? .15 : .17) : 0, width, height);
    camera.updateProjectionMatrix();
    fadeMaterial.uniforms.mobile.value = Number(tall);
    if (reduced.matches && canDraw()) draw(0);
  }

  function draw(dt: number) {
    time += dt;
    const response = reduced.matches ? 1 : 1 - Math.exp(-dt * 12);
    current += (desired - current) * response;
    if (Math.abs(desired - current) < .0001) current = desired;
    leanX += (pointerX - leanX) * response;
    leanY += (pointerY - leanY) * response;
    const open = 1 - current;
    // The camera comes nearer as the cube closes, and goes a little round it.
    const near = 1 - .33 * (1 - open * open);
    camera.position.set((6.2 - current * 1.5) * near + leanX * .35, 2.2 + 1.5 * near + leanY * .24, 11.2 * near);
    camera.lookAt(target.set(0, 1.45 + .95 * open, 0));
    lights[0].intensity = .5 + 4 * open;
    lights[1].intensity = 7 * open;
    lights[2].intensity = 2.6 + 6 * open;
    camera.updateMatrixWorld();
    if (blocks!.update(current, time, dt, line())) renderer.shadowMap.needsUpdate = true;
    dust!.update(time);
    renderer.render(scene, camera);
  }

  /** The line from the eye through the hand. The page may have scrolled under it since it last moved. */
  function line() {
    if (!hand || reduced.matches) return null;
    const { left, top } = canvas.getBoundingClientRect();
    at.set((hand.x - left) / width * 2 - 1, 1 - (hand.y - top) / height * 2);
    if (Math.abs(at.x) > 1 || Math.abs(at.y) > 1) return null;
    raycaster.setFromCamera(at, camera);
    return raycaster.ray;
  }

  function tick(now: number) {
    frame = 0;
    if (!canDraw() || reduced.matches) return;
    const elapsed = previous ? (now - previous) / 1000 : 1 / 60;
    previous = now;
    slow = elapsed > .026 ? slow + 1 : Math.max(0, slow - 1);
    if (slow > 80 && ratio > .75) {
      ratio = Math.max(.75, ratio * .85);
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height, false);
      slow = 0;
    }
    late = elapsed > .055 && elapsed < 1 ? late + 1 : Math.max(0, late - 1);
    if (late > 50 && ratio <= .75) { // Even so it can't keep up. Whoever shows this puts the picture there.
      canvas.dispatchEvent(new Event('tired', { bubbles: true }));
      return;
    }
    draw(Math.min(.05, elapsed));
    frame = requestAnimationFrame(tick);
  }
  function pause() {
    cancelAnimationFrame(frame);
    frame = 0;
    previous = 0;
  }
  function sync() {
    if (!canDraw()) { pause(); return; }
    if (reduced.matches) { pause(); draw(0); }
    else if (!frame) frame = requestAnimationFrame(tick);
  }
  function pointer(event: PointerEvent) {
    if (!fine.matches || reduced.matches) return;
    const rect = canvas.getBoundingClientRect();
    hand = { x: event.clientX, y: event.clientY };
    pointerX = T.MathUtils.clamp((event.clientX - rect.left) / rect.width * 2 - 1, -1, 1);
    pointerY = T.MathUtils.clamp(1 - (event.clientY - rect.top) / rect.height * 2, -1, 1);
  }
  function leave() { pointerX = pointerY = 0; hand = null; }
  // A finger does the same while it scrolls. These only listen, so the page scrolls as it always does.
  function finger(event: TouchEvent) { hand = { x: event.touches[0].clientX, y: event.touches[0].clientY }; }
  function contextLost(event: Event) { event.preventDefault(); lost = true; pause(); }
  function contextRestored() { lost = false; renderer.shadowMap.needsUpdate = true; resize(); sync(); }
  const intersection = new IntersectionObserver(entries => {
    visible = entries[0].isIntersecting;
    sync();
  });
  intersection.observe(canvas);
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  document.addEventListener('visibilitychange', sync);
  reduced.addEventListener('change', sync);
  window.addEventListener('pointermove', pointer, { passive: true });
  window.addEventListener('pointerout', leave);
  for (const name of ['touchstart', 'touchmove'] as const) canvas.addEventListener(name, finger, { passive: true });
  for (const name of ['touchend', 'touchcancel'] as const) canvas.addEventListener(name, leave, { passive: true });
  canvas.addEventListener('webglcontextlost', contextLost);
  canvas.addEventListener('webglcontextrestored', contextRestored);
  resize();
  /** Step by step, with a pause after each, so that whoever scrolls past doesn't feel it. */
  async function build() {
    const pause = async () => (await new Promise((done) => setTimeout(done, 24)), !disposed);
    if (!(await pause())) return;
    blocks = createBlocks(scene);
    if (!(await pause())) return;
    disposeDunes = await createDunes(scene, new T.Vector3(6.2, 0, 11.2), phone, pause);
    if (disposed) return disposeDunes();
    dust = createDust(scene, camera, phone);
    if (!(await pause())) return;
    await renderer.compileAsync(scene, camera);
    if (disposed) return;
    ready = true;
    current = desired;
    sync();
  }
  void build();
  return {
    progress(value) {
      if (disposed || !Number.isFinite(value)) return;
      desired = T.MathUtils.clamp(value, 0, 1);
      if (reduced.matches && canDraw()) draw(0);
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      pause();
      intersection.disconnect();
      observer.disconnect();
      document.removeEventListener('visibilitychange', sync);
      reduced.removeEventListener('change', sync);
      window.removeEventListener('pointermove', pointer);
      window.removeEventListener('pointerout', leave);
      canvas.removeEventListener('webglcontextlost', contextLost);
      canvas.removeEventListener('webglcontextrestored', contextRestored);
      blocks?.dispose(); disposeDunes?.(); dust?.dispose();
      key.shadow.dispose();
      fadeGeometry.dispose(); fadeMaterial.dispose();
      renderer.dispose();
    },
  };
}
