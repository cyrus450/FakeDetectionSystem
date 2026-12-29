import {
  AdditiveBlending,
  BufferGeometry,
  BufferAttribute,
  Camera,
  DoubleSide,
  Mesh,
  Points,
  Scene,
  ShaderMaterial,
  Texture,
  Vector2,
  Vector4,
  WebGLRenderer,
} from "three";
import { buildGeometry, buildLetters, buildSurface, sampleStride } from "./particle-geometry";
import {
  fragmentShader,
  glowVertex,
  letterFragment,
  letterVertex,
  surfaceFragment,
  surfaceVertex,
  vertexShader,
} from "./particle-shaders";

const HOLD = 8;
const MORPH = 1.85;
const smooth = (x: number) => x * x * (3 - 2 * x);

export interface Player {
  select: (index: number) => void;
  pause: (value: boolean) => void;
  dispose: () => void;
}

interface Options {
  canvas: HTMLCanvasElement;
  artwork: HTMLElement;
  // The dashboard follows card selection. Auth keeps its autonomous tour.
  embedded?: boolean;
  samples: Uint8Array;
  images: HTMLImageElement[];
  paused: boolean;
  onModule?: (index: number) => void;
  onFailure: () => void;
}

export { sampleStride };

export function createPlayer({
  canvas,
  artwork,
  embedded = false,
  samples,
  images,
  paused,
  onModule,
  onFailure,
}: Options): Player {
  const context = canvas.getContext("webgl2", {
    alpha: true,
    antialias: false,
    powerPreference: "low-power",
  });
  if (!context || samples.length % sampleStride)
    throw new Error("WebGL or particle data unavailable");
  const renderer = new WebGLRenderer({ canvas, context, alpha: true });
  renderer.setClearColor(0x000000, 0);
  renderer.debug.onShaderError = () => {
    throw new Error("Unable to compile hologram shaders");
  };
  const scene = new Scene();
  // The shaders project to the actual canvas bounds, including overscan on
  // ultrawide displays. Keep the camera transform itself at identity.
  const camera = new Camera();
  const geometry = buildGeometry(samples);
  const capacity = geometry.getAttribute("position").count;
  const compact = capacity <= 8192;
  const uniforms = {
    weights: { value: new Vector4(1, 0, 0, 0) },
    tilt: { value: new Vector2() },
    pointer: { value: new Vector2() },
    pulse: { value: new Vector2(9, 9) },
    time: { value: 0 },
    hover: { value: 0 },
    intro: { value: paused ? 1 : 0 },
    elapsed: { value: 10 },
    frameSize: { value: new Vector2(3, 2) },
    scalePx: { value: 1 },
    featherTop: { value: 0 },
  };
  const shader = {
    uniforms,
    vertexShader,
    fragmentShader,
    transparent: true,
    premultipliedAlpha: true,
    depthWrite: false,
    depthTest: false,
    blending: AdditiveBlending,
  };
  const particles = new Points(geometry, new ShaderMaterial(shader));
  const textures = images.map((image) => {
    const texture = new Texture(image);
    texture.flipY = false;
    texture.needsUpdate = true;
    return texture;
  });
  const surfaces = [0, 1, 2, 3].map((mode) => buildSurface(mode, compact));
  const layers = [0, 1, 2, 2, 2, 3].map((mode, index) => {
    const material = new ShaderMaterial({
      ...shader,
      uniforms: {
        ...uniforms,
        mode: { value: mode },
        layer: { value: index - 2 },
        art: { value: textures[mode === 3 ? 2 : mode] },
      },
      side: DoubleSide,
      vertexShader: surfaceVertex,
      fragmentShader: surfaceFragment,
    });
    material.forceSinglePass = true;
    return new Mesh(surfaces[mode], material);
  });
  const atlas = buildLetters();
  const letters = new Points(
    atlas.geometry,
    new ShaderMaterial({
      ...shader,
      uniforms: { ...uniforms, atlas: { value: atlas.texture } },
      vertexShader: letterVertex,
      fragmentShader: letterFragment,
    }),
  );
  const glowGeometry = new BufferGeometry();
  glowGeometry.setAttribute("position", new BufferAttribute(new Float32Array(1536 * 3), 3));
  const glow = new Points(
    glowGeometry,
    new ShaderMaterial({ ...shader, vertexShader: glowVertex }),
  );
  const objects = [...layers, glow, letters, particles];
  for (const object of objects) {
    object.frustumCulled = false;
    scene.add(object);
  }

  let current = 0,
    shown = 0,
    clock = 0,
    age = 0,
    duration = 0;
  let previous = 0,
    frame = 0,
    lastClick = -10,
    touchUntil = 0;
  let disposed = false,
    quality = 1,
    measured = 0,
    sampleTime = 0;
  let hovering = false,
    visible = true,
    velocity = 0;
  const start = uniforms.weights.value.clone();
  const end = start.clone();
  const targetTilt = new Vector2();
  const targetPointer = new Vector2();
  const point = new Vector2();
  const limited = navigator.hardwareConcurrency <= 4 || !matchMedia("(pointer:fine)").matches;

  function resize() {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return schedule();
    const pixelRatio = embedded ? Math.max(devicePixelRatio, 1.5) : devicePixelRatio;
    const dpr =
      Math.min(pixelRatio, limited ? 1.5 : 2, Math.sqrt(3800000 / (width * height))) *
      Math.pow(quality, 0.24);
    // Embedded views supply an already budgeted subset of the sample pack.
    const budget = embedded ? capacity : width < 520 ? 8192 : limited || width < 720 ? 32768 : 65536;
    const count = Math.min(capacity, Math.max(8192, budget * quality));
    renderer.setSize(Math.round(width * dpr), Math.round(height * dpr), false);
    const viewHeight = Math.max(2, (3 * height) / width);
    uniforms.frameSize.value.set((viewHeight * width) / height, viewHeight);
    uniforms.featherTop.value = Number(
      !embedded && (window.innerWidth < 900 || canvas.getBoundingClientRect().top > 1),
    );
    uniforms.scalePx.value = Math.max(0.52, height / viewHeight / 286) * dpr;
    geometry.setDrawRange(0, count);
    canvas.dataset.particles = String(count);
    if (!frame || paused) schedule();
  }

  function project(x: number, y: number) {
    const rect = canvas.getBoundingClientRect();
    return point
      .set((x - rect.left) / rect.width - 0.5, 0.5 - (y - rect.top) / rect.height)
      .multiply(uniforms.frameSize.value);
  }
  function move(event: PointerEvent) {
    if (paused || !canvas.clientHeight) return;
    const pos = project(event.clientX, event.clientY);
    if (!hovering) uniforms.pointer.value.copy(pos);
    targetPointer.copy(pos);
    targetTilt.set(Math.tanh(pos.x * 0.95), Math.tanh(pos.y * 1.25));
    hovering = true;
    artwork.style.setProperty("--x", event.offsetX + "px");
    artwork.style.setProperty("--y", event.offsetY + "px");
  }
  function leave() {
    hovering = false;
    targetTilt.set(0, 0);
  }
  function release(event: PointerEvent) {
    if (event.pointerType === "touch") {
      touchUntil = clock + 2;
      leave();
    }
  }
  function pulse(event: MouseEvent) {
    if (paused) return;
    lastClick = clock;
    uniforms.pulse.value.copy(
      event.detail ? project(event.clientX, event.clientY) : point.set(0, 0),
    );
  }

  function select(index: number, manual = true) {
    if (disposed) return;
    start.copy(uniforms.weights.value);
    end.set(0, 0, 0, 0).setComponent(index, 1);
    duration = paused || start.equals(end) ? 0 : embedded ? 0.88 : manual ? 1.56 : MORPH;
    current = index;
    age = 0;
    if (paused) render();
  }

  function render() {
    const w = uniforms.weights.value;
    const fraction = duration ? Math.min(age / duration, 1) : 1;
    w.lerpVectors(start, end, smooth(fraction));
    let dominant = 0;
    for (let i = 1; i < 4; i++) {
      if (w.getComponent(i) > w.getComponent(dominant)) dominant = i;
    }
    if (dominant !== shown) {
      shown = dominant;
      onModule?.(shown);
    }
    uniforms.time.value = clock;
    uniforms.elapsed.value = clock - lastClick;
    for (const layer of layers)
      layer.visible = w.getComponent(layer.material.uniforms.mode.value) > 0.0001;
    letters.visible = w.w > 0.001;
    glow.visible = w.z > 0.001;
    // An occasional optical sweep. No timers run independently of the renderer.
    const scan = ((clock + 0.4) % 7.6) / 3.65;
    const intensity = paused || scan >= 1 ? 0 : Math.sin(Math.PI * scan) * w.x;
    artwork.style.setProperty("--beam", String(intensity));
    if (intensity > 0) artwork.style.setProperty("--scan", 12 + scan * 69 + "%");
    try {
      renderer.render(scene, camera);
    } catch {
      fail();
    }
  }

  function draw(now: number) {
    if (disposed || paused || document.hidden || !visible) return;
    const dt = previous ? Math.min(0.08, (now - previous) / 1000) : 0;
    previous = now;
    clock += dt;
    uniforms.intro.value = smooth(Math.min(1, clock / 0.78));
    if (age < duration || (!hovering && clock >= touchUntil)) age += dt;
    if (!embedded && age >= duration + HOLD) select((current + 1) % 4, false);
    uniforms.tilt.value.lerp(targetTilt, 1 - Math.exp(-6 * dt));
    uniforms.pointer.value.lerp(targetPointer, 1 - Math.exp(-24 * dt));
    // Substep the damped spring for stable recovery on slower devices.
    for (let left = dt; left > 0; left -= 0.012) {
      const step = Math.min(0.012, left);
      velocity += ((Number(hovering) - uniforms.hover.value) * 298 - velocity * 25) * step;
      uniforms.hover.value += velocity * step;
    }
    if (clock > 1 && dt > 0 && quality > 0.25) {
      measured++;
      sampleTime += dt;
      if (sampleTime >= 2.5) {
        if (measured / sampleTime < 36) {
          quality *= 0.5;
          resize();
        }
        measured = sampleTime = 0;
      }
    }
    render();
    if (!disposed) frame = requestAnimationFrame(draw);
  }
  function schedule() {
    cancelAnimationFrame(frame);
    frame = previous = 0;
    if (disposed || document.hidden || !visible || !canvas.clientHeight) return;
    if (paused) render();
    else frame = requestAnimationFrame(draw);
  }
  function pause(value: boolean) {
    paused = value;
    if (value) {
      leave();
      age = duration;
      clock = Math.max(0.78, clock);
      uniforms.intro.value = 1;
      velocity = uniforms.hover.value = 0;
      uniforms.tilt.value.set(0, 0);
      lastClick = -10;
    }
    schedule();
  }
  function fail() {
    if (disposed) return;
    dispose();
    onFailure();
  }
  const observer = new ResizeObserver(resize);
  const viewport = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    schedule();
  });
  const listeners = new AbortController();
  const options = { signal: listeners.signal, passive: true };
  function dispose() {
    if (disposed) return;
    disposed = true;
    cancelAnimationFrame(frame);
    observer.disconnect();
    viewport.disconnect();
    listeners.abort();
    for (const resource of [...surfaces, ...textures, geometry, atlas.texture, atlas.geometry])
      resource.dispose();
    for (const object of objects) object.material.dispose();
    glowGeometry.dispose();
    renderer.dispose();
  }
  observer.observe(canvas);
  viewport.observe(canvas);
  document.addEventListener("visibilitychange", schedule, options);
  canvas.addEventListener("webglcontextlost", fail, options);
  artwork.addEventListener("pointermove", move, options);
  artwork.addEventListener("pointerdown", move, options);
  artwork.addEventListener("pointerleave", leave, options);
  artwork.addEventListener("pointercancel", leave, options);
  artwork.addEventListener("pointerup", release, options);
  artwork.addEventListener("click", pulse, options);
  window.addEventListener("blur", leave, options);
  resize();
  return { select, pause, dispose };
}
