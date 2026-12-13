/* Hero 3D sculpture. Procedural geometry, no external assets.
   The CSS fallback stays visible until the first WebGL frame is on screen. */
const stage = document.querySelector("[data-hero3d]");

function webglAvailable() {
  try {
    const probe = document.createElement("canvas");
    return Boolean(probe.getContext("webgl2") || probe.getContext("webgl"));
  } catch {
    return false;
  }
}

const whenIdle = () => new Promise((resolve) => {
  if ("requestIdleCallback" in window) requestIdleCallback(resolve, { timeout: 1200 });
  else setTimeout(resolve, 300);
});

export async function initHero() {
  if (!stage || !webglAvailable()) return;                     // keep the CSS fallback
  if (navigator.connection && navigator.connection.saveData) return;
  if ((navigator.hardwareConcurrency || 4) <= 2) return;       // very low-end devices keep the fallback

  await whenIdle();                                            // text and buttons paint first
  let THREE, RoomEnvironment;
  try {
    const base = new URL("../vendor/three/", import.meta.url);
    [THREE, { RoomEnvironment }] = await Promise.all([
      import(new URL("three.module.min.js", base).href),
      import(new URL("RoomEnvironment.js", base).href),
    ]);
  } catch {
    return;                                                    // offline or blocked: fallback remains
  }

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const accentValue = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#c6ff3d";
  const accent = new THREE.Color(accentValue);

  const canvas = document.createElement("canvas");
  canvas.className = "hero-canvas";
  stage.appendChild(canvas);

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  } catch {
    canvas.remove();
    return;
  }
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.6;

  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
  camera.position.set(0, 0, 7.4);

  const group = new THREE.Group();
  scene.add(group);

  const sculpture = new THREE.Mesh(
    new THREE.TorusKnotGeometry(1.25, 0.38, 260, 36, 2, 3),
    new THREE.MeshPhysicalMaterial({ color: 0xd9d4c7, metalness: 1, roughness: 0.2, clearcoat: 0.6, clearcoatRoughness: 0.25 })
  );
  group.add(sculpture);

  const orb = new THREE.Mesh(new THREE.SphereGeometry(0.15, 32, 32), new THREE.MeshBasicMaterial({ color: accent, toneMapped: false }));
  group.add(orb);

  const rim = new THREE.PointLight(accent, 30, 14, 2);
  rim.position.set(-3, 2, 3.5);
  scene.add(rim);
  const key = new THREE.DirectionalLight(0xffffff, 1.5);
  key.position.set(3, 4, 5);
  scene.add(key);

  // sizing
  let pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (!running) draw(performance.now());
  }
  new ResizeObserver(resize).observe(canvas);

  // input: pointer and touch both move the target; the canvas never receives events
  const target = { x: 0, y: 0 }, current = { x: 0, y: 0 };
  window.addEventListener("pointermove", (e) => {
    target.x = e.clientX / window.innerWidth - 0.5;
    target.y = e.clientY / window.innerHeight - 0.5;
  }, { passive: true });

  const start = performance.now();
  let running = false, frames = 0, slow = 0, last = start, ready = false;

  function draw(now) {
    const t = reduceMotion.matches ? 0 : (now - start) / 1000;
    current.x += (target.x - current.x) * 0.05;
    current.y += (target.y - current.y) * 0.05;
    const scroll = Math.min(window.scrollY / window.innerHeight, 1.2);
    group.rotation.y = t * 0.16 + (reduceMotion.matches ? 0.5 : current.x * 0.9) + scroll * 1.6;
    group.rotation.x = (reduceMotion.matches ? 0 : current.y * 0.5) + scroll * 0.4;
    group.position.y = scroll * 0.7;
    group.scale.setScalar(1 - scroll * 0.25);
    orb.position.set(Math.cos(t * 0.8) * 2.15, Math.sin(t * 0.6) * 1.2, Math.sin(t * 0.8) * 1.5);
    renderer.render(scene, camera);
    if (!ready) { ready = true; stage.classList.add("is-3d"); }
  }

  function loop(now) {
    if (!running) return;
    draw(now);
    // adaptive quality: drop pixel ratio once if early frames are slow
    if (frames++ < 90) {
      if (now - last > 28) slow += 1;
      if (frames === 90 && slow > 25 && pixelRatio > 1) { pixelRatio = 1; resize(); }
    }
    last = now;
    requestAnimationFrame(loop);
  }
  function play() { if (!running && !reduceMotion.matches && !document.hidden && inView) { running = true; requestAnimationFrame(loop); } }
  function pause() { running = false; }

  let inView = true;
  new IntersectionObserver(([entry]) => { inView = entry.isIntersecting; inView ? play() : pause(); }).observe(stage);
  document.addEventListener("visibilitychange", () => (document.hidden ? pause() : play()));
  reduceMotion.addEventListener("change", () => { pause(); draw(performance.now()); play(); });

  canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); pause(); stage.classList.remove("is-3d"); });
  canvas.addEventListener("webglcontextrestored", () => { ready = false; draw(performance.now()); play(); });

  resize();
  draw(performance.now());
  play();
}
