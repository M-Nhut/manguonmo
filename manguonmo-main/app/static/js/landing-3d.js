/* ==========================================================================
   TIN HỌC 11 — INTERACTIVE 3D KNOWLEDGE CORE (Three.js + Canvas2D Fallback)
   UI/UX Pro Max v4.0 Spatial Studio
   - ResizeObserver container-aware aspect & resolution updates
   - Mouse + Touch normalized NDC interactive orbit/tilt
   - IntersectionObserver & visibilitychange offscreen pause
   - Respects prefers-reduced-motion: reduce
   - 3 Live Theme Modes: OS & Hardware | CSDL & SQL | Anti-Cheat Shield
   ========================================================================== */

(function () {
  const MODE_PRESETS = {
    os: {
      label: 'Hệ điều hành & Kiến trúc 3D',
      sub: 'Nhân Linux • CPU Pipeline • I/O Bus',
      badge: 'CHỦ ĐỀ 1 • 5 BÀI',
      primaryHex: 0x14b8a6,
      secondaryHex: 0x2563eb,
      accentHex: 0xf59e0b,
      speed: 1.0,
      cssAccent: '#2DD4BF',
    },
    sql: {
      label: 'Cơ sở dữ liệu & Truy vấn SQL',
      sub: 'Khóa chính PK • JOIN • Lọc WHERE',
      badge: 'CHỦ ĐỀ 4–6 • 15 BÀI',
      primaryHex: 0x3b82f6,
      secondaryHex: 0x8b5cf6,
      accentHex: 0x2dd4bf,
      speed: 1.25,
      cssAccent: '#60A5FA',
    },
    shield: {
      label: 'Phòng thi Anti-Cheat 7 Cảm biến',
      sub: 'Khóa Fullscreen • Chống chuyển Tab • PIN',
      badge: 'ANTI-CHEAT v2.0',
      primaryHex: 0x10b981,
      secondaryHex: 0x0ea5e9,
      accentHex: 0xf43f5e,
      speed: 1.45,
      cssAccent: '#34D399',
    },
  };

  function initLanding3D() {
    const container = document.getElementById('hero-3d-canvas-wrap');
    const canvas = document.getElementById('hero-3d-canvas');
    if (!container || !canvas) return;

    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const titleEl = document.getElementById('hero-3d-mode-title');
    const subEl = document.getElementById('hero-3d-mode-sub');
    const badgeEl = document.getElementById('hero-3d-mode-badge');
    const modeButtons = document.querySelectorAll('[data-3d-mode]');

    let currentMode = 'os';
    let targetRotX = 0.18;
    let targetRotY = -0.35;
    let isVisible = true;
    let rafId = null;

    const updateModeHUD = (modeKey) => {
      const preset = MODE_PRESETS[modeKey] || MODE_PRESETS.os;
      if (titleEl) titleEl.textContent = preset.label;
      if (subEl) subEl.textContent = preset.sub;
      if (badgeEl) badgeEl.textContent = preset.badge;
      modeButtons.forEach((btn) => {
        const active = btn.getAttribute('data-3d-mode') === modeKey;
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        btn.classList.toggle('is-active', active);
      });
    };

    // Pointer + Touch NDC input (follows Three.js mobile touch guideline)
    const updatePointer = (clientX, clientY) => {
      const rect = container.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const nx = ((clientX - rect.left) / rect.width) * 2 - 1;
      const ny = -(((clientY - rect.top) / rect.height) * 2 - 1);
      targetRotY = nx * 0.75;
      targetRotX = -ny * 0.48;
    };

    container.addEventListener('pointermove', (e) => {
      if (prefersReduced) return;
      updatePointer(e.clientX, e.clientY);
    }, { passive: true });

    container.addEventListener('pointerleave', () => {
      targetRotX = 0.18;
      targetRotY = -0.35;
    }, { passive: true });

    canvas.addEventListener('touchstart', (e) => {
      if (prefersReduced || !e.touches.length) return;
      const t = e.touches[0];
      updatePointer(t.clientX, t.clientY);
    }, { passive: true });

    canvas.addEventListener('touchmove', (e) => {
      if (prefersReduced || !e.touches.length) return;
      const t = e.touches[0];
      updatePointer(t.clientX, t.clientY);
    }, { passive: true });

    // Try WebGL Three.js first; gracefully degrade to Canvas2D 3D wireframe projection
    let useThree = typeof window.THREE !== 'undefined';
    let renderer = null;

    if (useThree) {
      try {
        renderer = new window.THREE.WebGLRenderer({
          canvas,
          antialias: true,
          alpha: true,
          powerPreference: 'high-performance',
        });
      } catch (_err) {
        useThree = false;
      }
    }

    if (useThree && renderer) {
      runThreeScene(container, canvas, renderer, {
        prefersReduced,
        getMode: () => currentMode,
        getTargetRot: () => ({ x: targetRotX, y: targetRotY }),
        getVisible: () => isVisible && !document.hidden,
        setVisible: (v) => { isVisible = v; },
        onRegisterModeSetter: (setter) => {
          modeButtons.forEach((btn) => {
            btn.addEventListener('click', () => {
              const key = btn.getAttribute('data-3d-mode') || 'os';
              currentMode = key;
              updateModeHUD(key);
              setter(key);
            });
          });
        },
      });
    } else {
      runFallback2D3D(container, canvas, {
        prefersReduced,
        getMode: () => currentMode,
        getTargetRot: () => ({ x: targetRotX, y: targetRotY }),
        getVisible: () => isVisible && !document.hidden,
        setVisible: (v) => { isVisible = v; },
      });
      modeButtons.forEach((btn) => {
        btn.addEventListener('click', () => {
          const key = btn.getAttribute('data-3d-mode') || 'os';
          currentMode = key;
          updateModeHUD(key);
        });
      });
    }

    updateModeHUD(currentMode);

    // Pause when offscreen
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver((entries) => {
        isVisible = entries[0]?.isIntersecting ?? true;
      }, { threshold: 0.05 });
      io.observe(container);
    }

    // Cleanup handle
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }

  function runThreeScene(container, canvas, renderer, ctx) {
    const THREE = window.THREE;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
    camera.position.set(0, 0.35, 6.4);

    // Selective Studio Lighting (No shadow map pass over particles)
    const hemiLight = new THREE.HemisphereLight(0x99f6e4, 0x0f172a, 1.05);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
    keyLight.position.set(4.5, 5.5, 5.0);
    scene.add(keyLight);

    const rimLight = new THREE.PointLight(0x2dd4bf, 4.5, 18);
    rimLight.position.set(-4.2, 2.2, 2.8);
    scene.add(rimLight);

    const fillLight = new THREE.PointLight(0x3b82f6, 3.8, 18);
    fillLight.position.set(3.8, -2.5, 2.4);
    scene.add(fillLight);

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    // 1. Inner Faceted Knowledge Crystal Core
    const coreGeo = new THREE.IcosahedronGeometry(1.38, 1);
    const coreMat = new THREE.MeshPhysicalMaterial({
      color: MODE_PRESETS.os.primaryHex,
      emissive: 0x0a2e38,
      emissiveIntensity: 0.55,
      roughness: 0.16,
      metalness: 0.25,
      clearcoat: 1.0,
      clearcoatRoughness: 0.12,
      flatShading: true,
    });
    const coreMesh = new THREE.Mesh(coreGeo, coreMat);
    rootGroup.add(coreMesh);

    // 2. Outer Geometric Wireframe Cage
    const cageGeo = new THREE.IcosahedronGeometry(1.78, 1);
    const cageMat = new THREE.MeshBasicMaterial({
      color: 0x5eead4,
      wireframe: true,
      transparent: true,
      opacity: 0.28,
    });
    const cageMesh = new THREE.Mesh(cageGeo, cageMat);
    rootGroup.add(cageMesh);

    // 3. Dual Orbiting Holographic Torus Rings
    const ring1Geo = new THREE.TorusGeometry(2.35, 0.022, 16, 120);
    const ring1Mat = new THREE.MeshBasicMaterial({
      color: 0x2dd4bf,
      transparent: true,
      opacity: 0.65,
    });
    const ring1 = new THREE.Mesh(ring1Geo, ring1Mat);
    ring1.rotation.set(Math.PI * 0.38, 0.25, 0);
    rootGroup.add(ring1);

    const ring2Geo = new THREE.TorusGeometry(2.72, 0.016, 16, 120);
    const ring2Mat = new THREE.MeshBasicMaterial({
      color: 0x60a5fa,
      transparent: true,
      opacity: 0.5,
    });
    const ring2 = new THREE.Mesh(ring2Geo, ring2Mat);
    ring2.rotation.set(-Math.PI * 0.28, Math.PI * 0.32, 0.4);
    rootGroup.add(ring2);

    // 4. Orbiting Knowledge Satellite Nodes (OS / SQL / Cloud / Shield)
    const satGroup = new THREE.Group();
    rootGroup.add(satGroup);
    const satConfigs = [
      { geo: new THREE.OctahedronGeometry(0.24, 0), color: 0x2dd4bf, radius: 2.35, angle: 0.2, y: 0.45 },
      { geo: new THREE.BoxGeometry(0.32, 0.32, 0.32), color: 0x60a5fa, radius: 2.55, angle: 2.1, y: -0.5 },
      { geo: new THREE.CylinderGeometry(0.18, 0.18, 0.36, 12), color: 0xf59e0b, radius: 2.45, angle: 4.0, y: 0.25 },
      { geo: new THREE.TetrahedronGeometry(0.24, 0), color: 0xa78bfa, radius: 2.65, angle: 5.2, y: -0.35 },
    ];
    const satellites = satConfigs.map((cfg) => {
      const mat = new THREE.MeshStandardMaterial({
        color: cfg.color,
        emissive: cfg.color,
        emissiveIntensity: 0.32,
        roughness: 0.22,
        metalness: 0.45,
      });
      const mesh = new THREE.Mesh(cfg.geo, mat);
      mesh.userData = { radius: cfg.radius, angle: cfg.angle, y: cfg.y };
      satGroup.add(mesh);
      return mesh;
    });

    // 5. Starfield / Neural Data Particles (160 points — lightweight)
    const particleCount = 160;
    const positions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      const r = 2.6 + Math.random() * 2.8;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta) * 0.72;
      positions[i * 3 + 2] = r * Math.cos(phi);
    }
    const particleGeo = new THREE.BufferGeometry();
    particleGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    const particleMat = new THREE.PointsMaterial({
      color: 0x99f6e4,
      size: 0.055,
      transparent: true,
      opacity: 0.78,
      sizeAttenuation: true,
    });
    const particles = new THREE.Points(particleGeo, particleMat);
    rootGroup.add(particles);

    // Smooth color transition targets
    const targetPrimary = new THREE.Color(MODE_PRESETS.os.primaryHex);
    const targetSecondary = new THREE.Color(MODE_PRESETS.os.secondaryHex);
    const targetAccent = new THREE.Color(MODE_PRESETS.os.accentHex);

    ctx.onRegisterModeSetter((modeKey) => {
      const preset = MODE_PRESETS[modeKey] || MODE_PRESETS.os;
      targetPrimary.setHex(preset.primaryHex);
      targetSecondary.setHex(preset.secondaryHex);
      targetAccent.setHex(preset.accentHex);
      if (ctx.prefersReduced) {
        coreMat.color.copy(targetPrimary);
        ring1Mat.color.copy(targetPrimary);
        ring2Mat.color.copy(targetSecondary);
        rimLight.color.copy(targetPrimary);
        fillLight.color.copy(targetSecondary);
        renderer.render(scene, camera);
      }
    });

    // ResizeObserver (Container-aware — Three.js stack guideline)
    const resize = () => {
      const w = Math.max(container.clientWidth, 1);
      const h = Math.max(container.clientHeight, 1);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      if (ctx.prefersReduced) {
        renderer.render(scene, camera);
      }
    };
    resize();
    if ('ResizeObserver' in window) {
      const ro = new ResizeObserver(resize);
      ro.observe(container);
    } else {
      window.addEventListener('resize', resize);
    }

    // Static render for reduced-motion users
    if (ctx.prefersReduced) {
      satellites.forEach((sat) => {
        const d = sat.userData;
        sat.position.set(Math.cos(d.angle) * d.radius, d.y, Math.sin(d.angle) * d.radius);
      });
      renderer.render(scene, camera);
      return;
    }

    const clock = new THREE.Clock();
    let curRotX = 0.18;
    let curRotY = -0.35;

    function animate() {
      requestAnimationFrame(animate);
      if (!ctx.getVisible()) {
        clock.getDelta();
        return;
      }

      const dt = Math.min(clock.getDelta(), 0.05);
      const elapsed = clock.elapsedTime;
      const preset = MODE_PRESETS[ctx.getMode()] || MODE_PRESETS.os;
      const speed = preset.speed;

      // Smoothly interpolate theme colors
      coreMat.color.lerp(targetPrimary, dt * 3.5);
      ring1Mat.color.lerp(targetPrimary, dt * 3.5);
      ring2Mat.color.lerp(targetSecondary, dt * 3.5);
      rimLight.color.lerp(targetPrimary, dt * 3.5);
      fillLight.color.lerp(targetSecondary, dt * 3.5);
      cageMat.color.lerp(targetAccent, dt * 2.5);

      // Spring-damped pointer/touch tilt
      const target = ctx.getTargetRot();
      curRotX += (target.x - curRotX) * Math.min(1, dt * 5.2);
      curRotY += (target.y - curRotY) * Math.min(1, dt * 5.2);

      rootGroup.rotation.x = curRotX;
      rootGroup.rotation.y = curRotY;

      // Core & orbital animations
      coreMesh.rotation.y += dt * 0.42 * speed;
      coreMesh.rotation.x += dt * 0.21 * speed;
      coreMesh.position.y = Math.sin(elapsed * 1.4) * 0.11;

      cageMesh.rotation.y -= dt * 0.25 * speed;
      cageMesh.rotation.z += dt * 0.16 * speed;
      cageMesh.position.y = coreMesh.position.y;

      ring1.rotation.z += dt * 0.46 * speed;
      ring2.rotation.z -= dt * 0.34 * speed;
      particles.rotation.y += dt * 0.08 * speed;

      satellites.forEach((sat, idx) => {
        const d = sat.userData;
        const a = d.angle + elapsed * (0.48 + idx * 0.11) * speed;
        sat.position.set(
          Math.cos(a) * d.radius,
          d.y + Math.sin(elapsed * 1.6 + idx) * 0.22,
          Math.sin(a) * d.radius
        );
        sat.rotation.x += dt * 0.9;
        sat.rotation.y += dt * 1.1;
      });

      renderer.render(scene, camera);
    }

    animate();
  }

  // Lightweight Canvas2D 3D perspective projection fallback (works offline/no-WebGL)
  function runFallback2D3D(container, canvas, ctx) {
    const g = canvas.getContext('2d');
    if (!g) return;

    const vertices = [
      [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
      [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
    ];
    const edges = [
      [0, 1], [1, 2], [2, 3], [3, 0],
      [4, 5], [5, 6], [6, 7], [7, 4],
      [0, 4], [1, 5], [2, 6], [3, 7],
    ];

    let w = 400;
    let h = 340;
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = Math.max(container.clientWidth, 1);
      h = Math.max(container.clientHeight, 1);
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    if ('ResizeObserver' in window) {
      new ResizeObserver(resize).observe(container);
    }

    let t = 0;
    const draw = () => {
      if (!ctx.prefersReduced) requestAnimationFrame(draw);
      if (!ctx.getVisible()) return;
      t += 0.016;
      g.clearRect(0, 0, w, h);
      const cx = w / 2;
      const cy = h / 2;
      const scale = Math.min(w, h) * 0.24;
      const target = ctx.getTargetRot();
      const ax = t * 0.5 + target.x;
      const ay = t * 0.7 + target.y;

      const proj = vertices.map(([x, y, z]) => {
        const x1 = x * Math.cos(ay) - z * Math.sin(ay);
        const z1 = x * Math.sin(ay) + z * Math.cos(ay);
        const y2 = y * Math.cos(ax) - z1 * Math.sin(ax);
        const z2 = y * Math.sin(ax) + z1 * Math.cos(ax);
        const f = 3.6 / (3.6 + z2);
        return [cx + x1 * scale * f, cy + y2 * scale * f];
      });

      const preset = MODE_PRESETS[ctx.getMode()] || MODE_PRESETS.os;
      g.strokeStyle = preset.cssAccent;
      g.lineWidth = 2;
      g.beginPath();
      edges.forEach(([a, b]) => {
        g.moveTo(proj[a][0], proj[a][1]);
        g.lineTo(proj[b][0], proj[b][1]);
      });
      g.stroke();

      proj.forEach(([px, py]) => {
        g.fillStyle = '#FFFFFF';
        g.beginPath();
        g.arc(px, py, 3.5, 0, Math.PI * 2);
        g.fill();
      });
    };
    draw();
  }

  document.addEventListener('DOMContentLoaded', initLanding3D);
})();
