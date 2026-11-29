import { useEffect, useRef } from "react";
import * as THREE from "three";

// Requests travel left to right through three recovery strategies. Failures are simulated
// for illustration only; measured numbers live on the Results page.
const LANES = [
  { key: "standard_retry", color: 0xffb020, z: -2.4 },
  { key: "exponential_backoff", color: 0x4cc9f0, z: 0 },
  { key: "circuit_breaker", color: 0x12b5a0, z: 2.4 },
];
const CORAL = 0xff5a4e;

export default function Stage() {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch { return; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.domElement.style.cssText = "position:absolute;inset:0;width:100%;height:100%";
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.fog = new THREE.Fog(0x0c2340, 13, 28);
    const cam = new THREE.PerspectiveCamera(36, 1, 0.1, 60);
    const grid = new THREE.GridHelper(32, 32, 0x1f4f82, 0x16395f); grid.position.y = -0.7; scene.add(grid);

    const lanes = LANES.map((L) => {
      const curve = new THREE.CatmullRomCurve3([[-6, 0, L.z], [-2, 0.35, L.z], [2, 0.35, L.z], [6, 0, L.z]].map((p) => new THREE.Vector3(...p)));
      scene.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 60, 0.04, 6), new THREE.MeshBasicMaterial({ color: L.color, transparent: true, opacity: 0.45 })));
      const gp = curve.getPointAt(0.5); let gate;
      if (L.key === "circuit_breaker") { gate = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.3, 0.9), new THREE.MeshBasicMaterial({ color: L.color })); gate.position.set(gp.x, gp.y + 0.65, gp.z); }
      else { gate = new THREE.Mesh(new THREE.TorusGeometry(0.55, 0.05, 10, 40), new THREE.MeshBasicMaterial({ color: L.color })); gate.position.copy(gp); gate.rotation.y = Math.PI / 2; }
      scene.add(gate);
      return { ...L, curve, gate, gy: gate.position.y, fails: 0, open: false, openUntil: 0, timer: Math.random() };
    });
    const src = new THREE.Mesh(new THREE.IcosahedronGeometry(0.75, 1), new THREE.MeshBasicMaterial({ color: 0xffffff, wireframe: true, transparent: true, opacity: 0.85 }));
    src.position.set(-6.9, 0.2, 0); scene.add(src);
    const dst = new THREE.Mesh(new THREE.OctahedronGeometry(0.7), new THREE.MeshBasicMaterial({ color: 0x12b5a0 }));
    dst.position.set(6.9, 0.2, 0); scene.add(dst);

    const geo = new THREE.SphereGeometry(0.14, 12, 12), packets = [], tmp = new THREE.Vector3();
    let pulse = 0;
    const kill = (p, i) => { scene.remove(p.m); p.m.material.dispose(); packets.splice(i, 1); };
    function sim(dt, now) {
      const pf = 0.28 + 0.2 * Math.sin(now * 0.35);
      for (const l of lanes) {
        if (l.open && now > l.openUntil) { l.open = false; l.fails = 0; }
        l.timer -= dt;
        if (l.timer <= 0) {
          const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: l.color, transparent: true })); scene.add(m);
          packets.push({ m, l, t: 0, tested: false, tries: 0, state: "run", wait: 0, flash: 0, cache: false });
          l.timer = 0.8 + Math.random() * 0.7;
        }
        if (l.key === "circuit_breaker") {
          const target = l.open ? l.gy - 0.65 : l.gy;
          l.gate.position.y += (target - l.gate.position.y) * Math.min(1, dt * 8);
          l.gate.material.color.setHex(l.open ? CORAL : l.color);
        }
      }
      for (let i = packets.length - 1; i >= 0; i--) {
        const p = packets[i];
        if (p.state === "dead") { p.m.position.y -= dt * 1.6; p.m.material.opacity -= dt * 1.4; if (p.m.material.opacity <= 0) kill(p, i); continue; }
        if (p.flash > 0) { p.flash -= dt; if (p.flash <= 0 && !p.cache) p.m.material.color.setHex(p.l.color); }
        if (p.state === "wait") { p.wait -= dt; p.m.scale.setScalar(1 + 0.25 * Math.sin(now * 14)); if (p.wait <= 0) { p.state = "run"; p.m.scale.setScalar(1); } continue; }
        p.t += 0.2 * dt;
        if (!p.tested && p.t >= 0.5) {
          p.t = 0.5; p.tested = true;
          if (p.l.key === "circuit_breaker" && p.l.open) { p.cache = true; p.m.material.color.setHex(0xffffff); }
          else if (Math.random() < pf) {
            const k = p.l.key;
            if (k === "standard_retry" && p.tries < 3) { p.tries++; p.t = 0.34; p.tested = false; p.flash = 0.25; p.m.material.color.setHex(CORAL); }
            else if (k === "exponential_backoff" && p.tries < 3) { p.wait = 0.4 * 2 ** p.tries++; p.state = "wait"; p.tested = false; p.flash = 0.25; p.m.material.color.setHex(CORAL); }
            else {
              p.state = "dead"; p.m.material.color.setHex(CORAL);
              if (k === "circuit_breaker" && ++p.l.fails >= 3) { p.l.open = true; p.l.openUntil = now + 3.2; }
              continue;
            }
          }
        }
        p.l.curve.getPointAt(Math.min(p.t, 1), tmp); p.m.position.copy(tmp);
        if (p.t >= 1) { pulse = 1; kill(p, i); }
      }
      dst.scale.setScalar(1 + 0.35 * pulse); pulse = Math.max(0, pulse - dt * 3);
      src.rotation.y += dt * 0.4; dst.rotation.y -= dt * 0.6;
    }

    let mx = 0, my = 0, raf = 0, last = performance.now();
    const t0 = last;
    const place = (now) => {
      const a = Math.sin(now * 0.12) * 0.22 + mx * 0.18;
      cam.position.set(Math.sin(a) * 13, 3.8 + my * 0.5, Math.cos(a) * 13);
      cam.lookAt(0, 1.7, 0);
    };
    const fit = () => { const w = el.clientWidth, h = el.clientHeight; renderer.setSize(w, h, false); cam.aspect = w / h; cam.fov = w / h < 1 ? 52 : 36; cam.updateProjectionMatrix(); };
    const ro = new ResizeObserver(() => { fit(); if (reduce) renderer.render(scene, cam); }); ro.observe(el); fit();
    const onMove = (e) => { const r = el.getBoundingClientRect(); mx = ((e.clientX - r.left) / r.width - 0.5) * 2; my = ((e.clientY - r.top) / r.height - 0.5) * 2; };
    if (reduce) { for (let i = 0; i < 400; i++) sim(0.016, i * 0.016); place(6); renderer.render(scene, cam); }
    else {
      window.addEventListener("pointermove", onMove);
      const frame = (n) => { const dt = Math.min(0.05, (n - last) / 1000); last = n; const now = (n - t0) / 1000; sim(dt, now); place(now); renderer.render(scene, cam); raf = requestAnimationFrame(frame); };
      raf = requestAnimationFrame(frame);
    }
    return () => {
      cancelAnimationFrame(raf); ro.disconnect(); window.removeEventListener("pointermove", onMove);
      scene.traverse((o) => { o.geometry?.dispose?.(); o.material?.dispose?.(); });
      renderer.dispose(); renderer.domElement.remove();
    };
  }, []);
  return <div ref={ref} className="stage" aria-hidden="true" />;
}
