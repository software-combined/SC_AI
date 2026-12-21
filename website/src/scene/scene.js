// The 3D route diagram: assistants on the left, the Router in the middle,
// model providers on the right. Wording comes from the page (the labels are
// HTML elements this file only positions), so copy edits never touch it.
import {
  AmbientLight, BoxGeometry, BufferGeometry, Color, CylinderGeometry, DirectionalLight,
  EdgesGeometry, Float32BufferAttribute, Group, IcosahedronGeometry, Line, LineBasicMaterial,
  LineSegments, Mesh, MeshStandardMaterial, OctahedronGeometry, PerspectiveCamera, PointLight,
  Points, PointsMaterial, QuadraticBezierCurve3, RingGeometry, Scene, Vector3, WebGLRenderer,
} from 'three';

const PINK = 0xff2178;
const CYAN = 0x40adff;
const YELLOW = 0xffed76;
const PANEL = 0x2a2e3d;

// Layout in scene units for the wide view. The narrow view turns it on its side.
const NODES = {
  codex: { kind: 'assistant', at: [-4.6, 1.9, 0.4] },
  'claude-code': { kind: 'assistant', at: [-5.0, 0, -0.3] },
  'claude-desktop': { kind: 'assistant', at: [-4.6, -1.9, 0.4] },
  router: { kind: 'router', at: [0, 0, 0] },
  openai: { kind: 'provider', at: [4.7, 2.7, -0.2], color: CYAN },
  anthropic: { kind: 'provider', at: [5.2, 0.9, 0.5], color: CYAN },
  openrouter: { kind: 'provider', at: [5.2, -0.9, -0.4], color: YELLOW },
  bedrock: { kind: 'provider', at: [4.7, -2.7, 0.3], color: YELLOW },
};
const ZONES = { 'zone-local': [-3.2, 3.3, 0], 'zone-remote': [4.9, 3.6, 0] };
const SUBSCRIPTION = { openai: 'openai', anthropic: 'anthropic' };
const PACKETS = 4;

const place = (at, vertical) =>
  (vertical ? new Vector3(at[1] * 1.25, -at[0] * 0.92, at[2]) : new Vector3(...at));

function solid(geometry, color, edge) {
  const mesh = new Mesh(geometry, new MeshStandardMaterial({
    color, flatShading: true, roughness: 0.55, metalness: 0.15, transparent: true,
  }));
  mesh.add(new LineSegments(new EdgesGeometry(geometry),
    new LineBasicMaterial({ color: edge, transparent: true })));
  return mesh;
}

function hexRing(radius, color) {
  const ring = new Mesh(new RingGeometry(radius, radius + 0.07, 6, 1),
    new MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.9, side: 2 }));
  ring.rotation.x = Math.PI / 2;
  return ring;
}

export function createScene(figure, { reducedMotion }) {
  const holder = figure.querySelector('.scene-canvas');
  const renderer = new WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  holder.append(renderer.domElement);

  const scene = new Scene();
  const camera = new PerspectiveCamera(34, 1, 0.1, 100);
  const world = new Group();
  scene.add(world, new AmbientLight(0xffffff, 0.75));
  const key = new DirectionalLight(0xffffff, 2.2);
  key.position.set(3, 6, 8);
  const glow = new PointLight(PINK, 30, 12);
  glow.position.set(0, 0.4, 2.2);
  scene.add(key, glow);

  // Nodes
  const nodes = {};
  const packetGeometry = new OctahedronGeometry(0.1);
  for (const [id, def] of Object.entries(NODES)) {
    let mesh;
    if (def.kind === 'router') {
      mesh = new Group();
      const body = solid(new CylinderGeometry(1.25, 1.25, 0.8, 6), PANEL, PINK);
      const core = new Mesh(new IcosahedronGeometry(0.34, 0),
        new MeshStandardMaterial({ color: YELLOW, emissive: YELLOW, emissiveIntensity: 0.7, flatShading: true }));
      core.position.y = 0.85;
      const upper = hexRing(1.55, PINK);
      upper.position.y = 0.62;
      const lower = hexRing(1.8, CYAN);
      lower.position.y = -0.62;
      mesh.add(body, core, upper, lower);
      mesh.rotation.x = 0.5;
      mesh.userData = { body, core, upper, lower };
    } else if (def.kind === 'assistant') {
      mesh = solid(new BoxGeometry(0.95, 0.95, 0.95), PANEL, 0xf4f4f8);
    } else {
      mesh = solid(new OctahedronGeometry(0.62, 0), PANEL, def.color);
    }
    world.add(mesh);
    nodes[id] = { ...def, mesh, level: 1, target: 1, label: figure.querySelector(`[data-node="${id}"]`) };
  }

  // Links: each assistant to the Router, and the Router to each provider.
  const links = [];
  for (const [id, def] of Object.entries(NODES)) {
    if (def.kind === 'router') continue;
    const line = new Line(new BufferGeometry(), new LineBasicMaterial({ transparent: true }));
    const packets = Array.from({ length: PACKETS }, () => {
      const packet = new Mesh(packetGeometry, new MeshStandardMaterial({ transparent: true, flatShading: true }));
      world.add(packet);
      return packet;
    });
    world.add(line);
    links.push({
      id, inbound: def.kind === 'assistant', line, packets,
      color: new Color(def.color ?? PINK), tint: new Color(def.color ?? PINK), level: 0.6, target: 0.6,
      speed: 0.16 + (links.length % 3) * 0.03,
    });
  }

  // Depth: a drifting field of points behind the diagram.
  const dust = [];
  for (let i = 0; i < 260; i += 1) {
    dust.push((Math.random() - 0.5) * 26, (Math.random() - 0.5) * 16, -2 - Math.random() * 9);
  }
  const dustGeometry = new BufferGeometry();
  dustGeometry.setAttribute('position', new Float32BufferAttribute(dust, 3));
  const field = new Points(dustGeometry,
    new PointsMaterial({ color: 0x88ceff, size: 0.05, transparent: true, opacity: 0.55 }));
  scene.add(field);

  let vertical = false;
  let width = 0;
  let height = 0;

  function layout() {
    width = holder.clientWidth;
    height = holder.clientHeight;
    if (!width || !height) return;
    const aspect = width / height;
    vertical = aspect < 1.25;
    renderer.setSize(width, height, false);
    camera.aspect = aspect;
    // Keep the whole diagram in frame, whatever the shape of the container.
    const halfWide = vertical ? 4.6 : 7.4;
    const halfTall = vertical ? 6.6 : 4.4;
    const tan = Math.tan((camera.fov * Math.PI) / 360);
    camera.position.set(0, 0, Math.max(halfWide / (tan * aspect), halfTall / tan));
    camera.updateProjectionMatrix();
    for (const node of Object.values(nodes)) node.mesh.position.copy(place(node.at, vertical));
    for (const link of links) {
      const end = nodes[link.id].mesh.position;
      const from = link.inbound ? end : nodes.router.mesh.position;
      const to = link.inbound ? nodes.router.mesh.position : end;
      const mid = from.clone().lerp(to, 0.5).add(new Vector3(0, 0, 1.4));
      link.curve = new QuadraticBezierCurve3(from.clone(), mid, to.clone());
      link.line.geometry.setFromPoints(link.curve.getPoints(40));
    }
  }

  const pointer = { x: 0, y: 0 };
  let progress = 0;
  const tilt = { x: 0, y: 0 };
  const projected = new Vector3();

  // `drop` is how far below the object, in scene units, the label sits.
  function positionLabel(element, position, drop) {
    if (!element) return;
    projected.copy(position);
    projected.y -= drop;
    projected.applyMatrix4(world.matrixWorld).project(camera);
    const x = (projected.x * 0.5 + 0.5) * width;
    const y = (-projected.y * 0.5 + 0.5) * height;
    element.style.transform = `translate(-50%, 0) translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
  }

  function frame(time, delta) {
    const ease = reducedMotion ? 1 : Math.min(1, delta * 5);
    // The view starts at an angle and squares up as the route explorer scrolls in.
    const swing = (vertical ? -0.28 : -0.42) * (1 - progress);
    tilt.y += (swing + pointer.x * 0.16 - tilt.y) * ease;
    tilt.x += (0.1 - pointer.y * 0.1 - tilt.x) * ease;
    world.rotation.set(tilt.x, tilt.y, 0);
    world.updateMatrixWorld();
    field.rotation.y = time * 0.01 + pointer.x * 0.03;

    const { body, core, upper, lower } = nodes.router.mesh.userData;
    body.rotation.y = time * 0.25;
    upper.rotation.z = time * 0.4;
    lower.rotation.z = -time * 0.3;
    core.rotation.y = time * 0.9;
    core.position.y = 0.85 + Math.sin(time * 1.6) * 0.06;

    for (const [id, node] of Object.entries(nodes)) {
      node.level += (node.target - node.level) * ease;
      if (node.kind !== 'router') {
        node.mesh.rotation.y = time * 0.3 + node.at[1];
        node.mesh.rotation.x = node.kind === 'provider' ? 0 : 0.35;
        node.mesh.position.z = node.at[2] + Math.sin(time * 0.8 + node.at[1]) * 0.12;
        node.mesh.scale.setScalar(0.82 + node.level * 0.26);
        node.mesh.material.opacity = 0.25 + node.level * 0.75;
        node.mesh.children[0].material.opacity = 0.2 + node.level * 0.8;
      }
      positionLabel(node.label, node.mesh.position, id === 'router' ? 1.75 : 0.95);
      node.label?.classList.toggle('dim', node.target < 0.5);
    }
    for (const [id, at] of Object.entries(ZONES)) {
      positionLabel(figure.querySelector(`[data-node="${id}"]`), place(at, vertical), 0);
    }

    for (const link of links) {
      link.level += (link.target - link.level) * ease;
      link.color.lerp(link.tint, ease);
      link.line.material.color.copy(link.color);
      link.line.material.opacity = 0.08 + link.level * 0.5;
      link.packets.forEach((packet, i) => {
        const t = (time * link.speed + i / PACKETS) % 1;
        packet.position.copy(link.curve.getPoint(t));
        packet.rotation.set(time * 2, time * 3, 0);
        packet.material.color.copy(link.color);
        packet.material.emissive.copy(link.color);
        packet.material.emissiveIntensity = 0.8;
        // Fade in and out at the ends so packets do not pop.
        packet.material.opacity = Math.max(0, link.level - 0.15) * Math.sin(t * Math.PI);
      });
    }
    renderer.render(scene, camera);
  }

  // Run only while the diagram is on screen and the tab is visible.
  let running = false;
  let visible = false;
  let last = 0;
  let clock = 0;
  function tick(now) {
    if (!running) return;
    const delta = Math.min(0.05, (now - last) / 1000);
    last = now;
    clock += delta;
    frame(clock, delta);
    requestAnimationFrame(tick);
  }
  function still() {
    if (!running && width) frame(clock, 1);
  }
  function update() {
    const should = visible && !document.hidden && !reducedMotion;
    if (should && !running) {
      running = true;
      last = performance.now();
      requestAnimationFrame(tick);
    } else if (!should) {
      running = false;
      still();
    }
  }
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; update(); }).observe(holder);
  document.addEventListener('visibilitychange', update);
  new ResizeObserver(() => { layout(); still(); }).observe(holder);
  if (!reducedMotion) {
    window.addEventListener('pointermove', (event) => {
      pointer.x = (event.clientX / window.innerWidth) * 2 - 1;
      pointer.y = (event.clientY / window.innerHeight) * 2 - 1;
    }, { passive: true });
  }
  layout();

  return {
    // Light one path: assistant to Router to provider. Cyan for subscription
    // traffic, yellow for traffic that uses a separate external key.
    setRoute(assistant, provider) {
      const tint = SUBSCRIPTION[provider] ? CYAN : YELLOW;
      for (const node of Object.values(nodes)) {
        node.target = node.kind === 'router' || node === nodes[assistant] || node === nodes[provider] ? 1 : 0.15;
      }
      for (const link of links) {
        const on = link.id === assistant || link.id === provider;
        link.target = on ? 1 : 0.05;
        if (on) link.tint.set(tint);
      }
      still();
    },
    setProgress(value) {
      progress = value;
      still();
    },
  };
}
