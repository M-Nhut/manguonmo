/* ==========================================================================
   TIN HỌC 11 — INTERACTIVE 3D KNOWLEDGE CORE (Three.js + Canvas2D Fallback)
   Mô hình kiến thức Tin học 11
   - ResizeObserver container-aware aspect & resolution updates
   - Mouse + Touch normalized NDC interactive orbit/tilt
   - IntersectionObserver & visibilitychange offscreen pause
   - Respects prefers-reduced-motion: reduce
   - 3 Live Theme Modes: OS & Hardware | CSDL & SQL | Anti-Cheat Shield
   ========================================================================== */

(function () {
  const MODE_PRESETS = {
    os: {
      label: 'Hiểu cách máy tính hoạt động',
      sub: 'Phần cứng, hệ điều hành và phần mềm ứng dụng',
      badge: 'CHỦ ĐỀ 1 • 5 BÀI',
      primaryHex: 0x0b4fd8,
      secondaryHex: 0x60a5fa,
      accentHex: 0x93c5fd,
      speed: 1.0,
      cssAccent: '#0B4FD8',
    },
    sql: {
      label: 'Thực hành truy vấn SQL',
      sub: 'Thiết kế bảng và thực hành truy vấn SQL cơ bản.',
      badge: 'CHỦ ĐỀ 4–6 • 15 BÀI',
      primaryHex: 0x0b4fd8,
      secondaryHex: 0x60a5fa,
      accentHex: 0x93c5fd,
      speed: 1.25,
      cssAccent: '#0B4FD8',
    },
    shield: {
      label: 'Giám sát phòng thi trực tuyến',
      sub: 'Mã PIN, theo dõi trạng thái bài thi',
      badge: 'GIÁM SÁT PHÒNG THI',
      primaryHex: 0x0b4fd8,
      secondaryHex: 0x60a5fa,
      accentHex: 0x93c5fd,
      speed: 1.0,
      cssAccent: '#0B4FD8',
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

    let currentMode = 'shield';
    let targetRotX = 0.18;
    let targetRotY = -0.35;
    let isVisible = true;
    let setSceneMode = () => {};

    const updateModeHUD = (modeKey) => {
      const preset = MODE_PRESETS[modeKey] || MODE_PRESETS.os;
      if (titleEl) titleEl.textContent = preset.label;
      if (subEl) subEl.textContent = preset.sub;
      if (badgeEl) badgeEl.textContent = preset.badge;
      modeButtons.forEach((btn) => {
        const active = btn.getAttribute('data-3d-mode') === modeKey;
        btn.setAttribute('aria-selected', active ? 'true' : 'false');
        btn.tabIndex = active ? 0 : -1;
        btn.classList.toggle('is-active', active);
      });
    };

    const selectMode = (modeKey) => {
      if (!MODE_PRESETS[modeKey]) return;
      currentMode = modeKey;
      targetRotX = 0.18;
      targetRotY = -0.35;
      updateModeHUD(modeKey);
      setSceneMode(modeKey);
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
          setSceneMode = setter;
        },
      });
    } else {
      runFallback2D3D(container, canvas, {
        prefersReduced,
        getMode: () => currentMode,
        getTargetRot: () => ({ x: targetRotX, y: targetRotY }),
        getVisible: () => isVisible && !document.hidden,
        setVisible: (v) => { isVisible = v; },
        onRegisterModeSetter: (setter) => {
          setSceneMode = setter;
        },
      });
    }

    modeButtons.forEach((btn, index) => {
      btn.addEventListener('click', () => {
        selectMode(btn.getAttribute('data-3d-mode'));
      });
      btn.addEventListener('keydown', (event) => {
        let nextIndex = index;
        if (event.key === 'ArrowRight') nextIndex = (index + 1) % modeButtons.length;
        else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + modeButtons.length) % modeButtons.length;
        else if (event.key === 'Home') nextIndex = 0;
        else if (event.key === 'End') nextIndex = modeButtons.length - 1;
        else return;
        event.preventDefault();
        const nextButton = modeButtons[nextIndex];
        selectMode(nextButton.getAttribute('data-3d-mode'));
        nextButton.focus();
      });
    });

    updateModeHUD(currentMode);

    // Pause when offscreen
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver((entries) => {
        isVisible = entries[0]?.isIntersecting ?? true;
      }, { threshold: 0.05 });
      io.observe(container);
    }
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
    camera.lookAt(0, 0, 0);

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

    const shieldGroup = new THREE.Group();
    const sqlGroup = new THREE.Group();
    const osGroup = new THREE.Group();
    const modeGroups = { shield: shieldGroup, sql: sqlGroup, os: osGroup };
    rootGroup.add(shieldGroup, sqlGroup, osGroup);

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
    shieldGroup.add(coreMesh);

    const addOutlinedMesh = (group, geometry, material, edgeMaterial) => {
      const mesh = new THREE.Mesh(geometry, material);
      const outline = new THREE.LineSegments(new THREE.EdgesGeometry(geometry), edgeMaterial);
      group.add(mesh, outline);
      return { mesh, outline };
    };
    const makeEdgeMaterial = () => new THREE.LineBasicMaterial({
      color: 0x93c5fd,
      transparent: true,
      opacity: 0.32,
    });
    const sqlMat = coreMat.clone();
    const sqlTopMat = coreMat.clone();
    const shapeMaterials = [sqlMat];
    sqlTopMat.color.setHex(0x60a5fa);
    const sqlEdgeMat = makeEdgeMaterial();
    const sqlBandMat = new THREE.MeshBasicMaterial({
      color: 0x93c5fd,
      transparent: true,
      opacity: 0.72,
    });
    [-0.5, 0, 0.5].forEach((y, index) => {
      const radius = 0.95;
      const material = index === 2 ? sqlTopMat : sqlMat;
      const cylinder = new THREE.CylinderGeometry(radius, radius, 0.38, 12, 1, false);
      const { mesh, outline } = addOutlinedMesh(sqlGroup, cylinder, material, sqlEdgeMat);
      mesh.position.y = y;
      outline.position.y = y;
      const band = new THREE.Mesh(
        new THREE.TorusGeometry(radius * 1.005, 0.018, 6, 36),
        sqlBandMat,
      );
      band.position.y = y;
      sqlGroup.add(band);
    });

    const osMat = coreMat.clone();
    shapeMaterials.push(osMat);
    const osEdgeMat = makeEdgeMaterial();
    [
      { y: -0.59, width: 2.15, depth: 1.35, thickness: 0.26 },
      { y: 0, width: 1.85, depth: 1.16, thickness: 0.22 },
      { y: 0.55, width: 1.5, depth: 0.94, thickness: 0.18 },
    ].forEach((layer) => {
      const geometry = new THREE.BoxGeometry(layer.width, layer.thickness, layer.depth);
      const { mesh, outline } = addOutlinedMesh(osGroup, geometry, osMat, osEdgeMat);
      mesh.position.y = layer.y;
      outline.position.y = layer.y;
    });

    const createModeAccessories = (group, orbitRadius) => {
      const orbitGroup = new THREE.Group();
      group.add(orbitGroup);

      const orbit = new THREE.Mesh(
        new THREE.TorusGeometry(orbitRadius * 0.94, 0.014, 8, 72),
        new THREE.MeshBasicMaterial({
          color: 0x93c5fd,
          transparent: true,
          opacity: 0.42,
        }),
      );
      orbit.rotation.x = Math.PI / 2 - Math.PI / 8 - Math.PI / 12;
      group.add(orbit);

      const cube = new THREE.Mesh(
        new THREE.BoxGeometry(0.22, 0.22, 0.22),
        new THREE.MeshStandardMaterial({
          color: 0x2dd4bf,
          emissive: 0x2dd4bf,
          emissiveIntensity: 0.32,
          roughness: 0.22,
          metalness: 0.45,
        }),
      );
      const smallCylinder = new THREE.Mesh(
        new THREE.CylinderGeometry(0.13, 0.13, 0.28, 10),
        new THREE.MeshStandardMaterial({
          color: 0xf59e0b,
          emissive: 0xf59e0b,
          emissiveIntensity: 0.32,
          roughness: 0.22,
          metalness: 0.45,
        }),
      );
      cube.position.set(orbitRadius, 0.12, 0);
      smallCylinder.position.set(-orbitRadius, -0.12, 0);
      orbitGroup.add(cube, smallCylinder);
      return { orbitGroup, orbitRadius };
    };
    const sqlAccessories = createModeAccessories(sqlGroup, 1.2);
    const osAccessories = createModeAccessories(osGroup, 1.28);
    const expandOrbitPath = (box, group, orbitRadius) => {
      group.updateMatrixWorld(true);
      const halfSize = 0.16;
      for (let i = 0; i < 16; i++) {
        const angle = (i / 16) * Math.PI * 2;
        [-0.12, 0.12].forEach((y) => {
          [-1, 1].forEach((xSign) => {
            [-1, 1].forEach((ySign) => {
              [-1, 1].forEach((zSign) => {
                box.expandByPoint(group.localToWorld(new THREE.Vector3(
                  Math.cos(angle) * orbitRadius + xSign * halfSize,
                  y + ySign * halfSize,
                  Math.sin(angle) * orbitRadius + zSign * halfSize,
                )));
              });
            });
          });
        });
      }
    };
    const centerGroup = (group, orbitRadius) => {
      rootGroup.rotation.set(0, 0, 0);
      rootGroup.updateMatrixWorld(true);
      group.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(group);
      expandOrbitPath(box, group, orbitRadius);
      const center = box.getCenter(new THREE.Vector3());
      group.position.sub(center);
      group.updateMatrixWorld(true);
    };
    const modelTilt = Math.PI / 8 - 0.18;
    sqlGroup.rotation.x = modelTilt;
    osGroup.rotation.x = modelTilt;
    centerGroup(sqlGroup, sqlAccessories.orbitRadius);
    centerGroup(osGroup, osAccessories.orbitRadius);

    // 2. Outer Geometric Wireframe Cage
    const cageGeo = new THREE.IcosahedronGeometry(1.78, 1);
    const cageMat = new THREE.MeshBasicMaterial({
      color: 0x5eead4,
      wireframe: true,
      transparent: true,
      opacity: 0.28,
    });
    const cageMesh = new THREE.Mesh(cageGeo, cageMat);
    shieldGroup.add(cageMesh);

    // 3. Dual Orbiting Holographic Torus Rings
    const ring1Geo = new THREE.TorusGeometry(2.35, 0.022, 16, 120);
    const ring1Mat = new THREE.MeshBasicMaterial({
      color: 0x2dd4bf,
      transparent: true,
      opacity: 0.65,
    });
    const ring1 = new THREE.Mesh(ring1Geo, ring1Mat);
    ring1.rotation.set(Math.PI * 0.38, 0.25, 0);
    shieldGroup.add(ring1);

    const ring2Geo = new THREE.TorusGeometry(2.72, 0.016, 16, 120);
    const ring2Mat = new THREE.MeshBasicMaterial({
      color: 0x60a5fa,
      transparent: true,
      opacity: 0.5,
    });
    const ring2 = new THREE.Mesh(ring2Geo, ring2Mat);
    ring2.rotation.set(-Math.PI * 0.28, Math.PI * 0.32, 0.4);
    shieldGroup.add(ring2);

    // 4. Orbiting Knowledge Satellite Nodes (OS / SQL / Cloud / Shield)
    const satGroup = new THREE.Group();
    shieldGroup.add(satGroup);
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
    shieldGroup.add(particles);

    const originalMaterialState = new WeakMap();
    const setGroupOpacity = (group, opacity) => {
      group.visible = opacity > 0;
      group.traverse((object) => {
        if (!object.material) return;
        const materials = Array.isArray(object.material) ? object.material : [object.material];
        materials.forEach((material) => {
          if (!originalMaterialState.has(material)) {
            originalMaterialState.set(material, {
              opacity: material.opacity,
              transparent: material.transparent,
              depthWrite: material.depthWrite,
            });
          }
          const original = originalMaterialState.get(material);
          material.opacity = original.opacity * opacity;
          const transparent = original.transparent || opacity < 1;
          if (material.transparent !== transparent) {
            material.transparent = transparent;
            material.needsUpdate = true;
          }
          material.depthWrite = opacity < 1 ? false : original.depthWrite;
        });
      });
    };

    const modeOpacity = { shield: 1, sql: 0, os: 0 };
    let opacityTransition = null;
    Object.entries(modeGroups).forEach(([key, group]) => {
      setGroupOpacity(group, modeOpacity[key]);
    });

    // Smooth color transition targets
    const targetPrimary = new THREE.Color(MODE_PRESETS.os.primaryHex);
    const targetSecondary = new THREE.Color(MODE_PRESETS.os.secondaryHex);
    const targetAccent = new THREE.Color(MODE_PRESETS.os.accentHex);

    const setMode = (modeKey) => {
      const preset = MODE_PRESETS[modeKey] || MODE_PRESETS.os;
      targetPrimary.setHex(preset.primaryHex);
      targetSecondary.setHex(preset.secondaryHex);
      targetAccent.setHex(preset.accentHex);
      sqlGroup.rotation.set(modelTilt, 0, 0);
      osGroup.rotation.set(modelTilt, 0, 0);
      [sqlAccessories, osAccessories].forEach((accessories) => {
        const [cube, smallCylinder] = accessories.orbitGroup.children;
        cube.rotation.set(0, 0, 0);
        smallCylinder.rotation.set(0, 0, 0);
        cube.position.set(accessories.orbitRadius, 0.12, 0);
        smallCylinder.position.set(-accessories.orbitRadius, -0.12, 0);
      });
      const targetOpacity = { shield: 0, sql: 0, os: 0 };
      targetOpacity[modeKey] = 1;
      if (ctx.prefersReduced) {
        Object.keys(modeOpacity).forEach((key) => {
          modeOpacity[key] = targetOpacity[key];
          setGroupOpacity(modeGroups[key], modeOpacity[key]);
        });
        coreMat.color.copy(targetPrimary);
        ring1Mat.color.copy(targetPrimary);
        ring2Mat.color.copy(targetSecondary);
        shapeMaterials.forEach((material) => material.color.copy(targetPrimary));
        rimLight.color.copy(targetPrimary);
        fillLight.color.copy(targetSecondary);
        renderer.render(scene, camera);
      } else {
        opacityTransition = {
          from: { ...modeOpacity },
          to: targetOpacity,
          elapsed: 0,
        };
      }
    };
    ctx.onRegisterModeSetter(setMode);

    const fitModeGroups = () => {
      const measure = (group, orbitRadius) => {
        rootGroup.updateMatrixWorld(true);
        group.updateMatrixWorld(true);
        camera.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(group);
        expandOrbitPath(box, group, orbitRadius);
        const projected = [];
        [box.min.x, box.max.x].forEach((x) => {
          [box.min.y, box.max.y].forEach((y) => {
            [box.min.z, box.max.z].forEach((z) => {
              projected.push(new THREE.Vector3(x, y, z).project(camera));
            });
          });
        });
        const xs = projected.map((point) => (point.x + 1) * container.clientWidth / 2);
        const ys = projected.map((point) => (1 - point.y) * container.clientHeight / 2);
        return {
          width: Math.max(...xs) - Math.min(...xs),
          height: Math.max(...ys) - Math.min(...ys),
        };
      };

      const originalRotation = rootGroup.rotation.clone();
      rootGroup.rotation.set(0.18, -0.35, 0);
      [
        ['sql', sqlAccessories.orbitRadius],
        ['os', osAccessories.orbitRadius],
      ].forEach(([key, orbitRadius]) => {
        const group = modeGroups[key];
        let low = 0;
        let high = 2.5;
        for (let i = 0; i < 18; i++) {
          const scale = (low + high) / 2;
          group.scale.setScalar(scale);
          const size = measure(group, orbitRadius);
          if (size.height <= container.clientHeight * 0.63
            && size.width <= container.clientWidth * 0.86) {
            low = scale;
          } else {
            high = scale;
          }
        }
        group.scale.setScalar(low);
      });
      rootGroup.rotation.copy(originalRotation);
      rootGroup.updateMatrixWorld(true);
    };

    // ResizeObserver (Container-aware — Three.js stack guideline)
    const resize = () => {
      const w = Math.max(container.clientWidth, 1);
      const h = Math.max(container.clientHeight, 1);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      fitModeGroups();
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

      if (opacityTransition) {
        opacityTransition.elapsed += dt;
        const progress = Math.min(opacityTransition.elapsed / 0.3, 1);
        const eased = progress * progress * (3 - 2 * progress);
        Object.keys(modeOpacity).forEach((key) => {
          modeOpacity[key] = opacityTransition.from[key]
            + (opacityTransition.to[key] - opacityTransition.from[key]) * eased;
          setGroupOpacity(modeGroups[key], modeOpacity[key]);
        });
        if (progress === 1) opacityTransition = null;
      }

      // Smoothly interpolate theme colors
      coreMat.color.lerp(targetPrimary, dt * 3.5);
      ring1Mat.color.lerp(targetPrimary, dt * 3.5);
      ring2Mat.color.lerp(targetSecondary, dt * 3.5);
      rimLight.color.lerp(targetPrimary, dt * 3.5);
      fillLight.color.lerp(targetSecondary, dt * 3.5);
      cageMat.color.lerp(targetAccent, dt * 2.5);
      shapeMaterials.forEach((material) => material.color.lerp(targetPrimary, dt * 3.5));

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
      sqlGroup.rotation.y += dt * 0.18 * speed;
      osGroup.rotation.y -= dt * 0.16 * speed;
      [sqlAccessories, osAccessories].forEach((accessories, idx) => {
        const angle = elapsed * 0.48 * speed + idx * 0.7;
        const [cube, smallCylinder] = accessories.orbitGroup.children;
        cube.position.set(
          Math.cos(angle) * accessories.orbitRadius,
          0.12 + Math.sin(elapsed * 1.6) * 0.08,
          Math.sin(angle) * accessories.orbitRadius,
        );
        smallCylinder.position.set(
          Math.cos(angle + Math.PI) * accessories.orbitRadius,
          -0.12 + Math.sin(elapsed * 1.6 + 1) * 0.08,
          Math.sin(angle + Math.PI) * accessories.orbitRadius,
        );
        cube.rotation.x += dt * 0.9;
        cube.rotation.y += dt * 1.1;
        smallCylinder.rotation.z += dt * 0.8;
      });

      renderer.render(scene, camera);
    }

    animate();
  }

  // Lightweight Canvas2D 3D perspective projection fallback (works offline/no-WebGL)
  function runFallback2D3D(container, canvas, ctx) {
    const g = canvas.getContext('2d');
    if (!g) return;

    const makeBox = (centerY, halfX, halfY, halfZ) => ({
      vertices: [
        [-halfX, centerY - halfY, -halfZ], [halfX, centerY - halfY, -halfZ],
        [halfX, centerY + halfY, -halfZ], [-halfX, centerY + halfY, -halfZ],
        [-halfX, centerY - halfY, halfZ], [halfX, centerY - halfY, halfZ],
        [halfX, centerY + halfY, halfZ], [-halfX, centerY + halfY, halfZ],
      ],
      edges: [
        [0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6],
        [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7],
      ],
    });

    const phi = (1 + Math.sqrt(5)) / 2;
    const normalizer = Math.sqrt(1 + phi * phi);
    const sphereVertices = [
      [-1, phi, 0], [1, phi, 0], [-1, -phi, 0], [1, -phi, 0],
      [0, -1, phi], [0, 1, phi], [0, -1, -phi], [0, 1, -phi],
      [phi, 0, -1], [phi, 0, 1], [-phi, 0, -1], [-phi, 0, 1],
    ].map(([x, y, z]) => [x / normalizer, y / normalizer, z / normalizer]);
    const sphereEdges = [];
    sphereVertices.forEach((a, i) => {
      sphereVertices.slice(i + 1).forEach((b, offset) => {
        const distance = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2;
        if (distance < 1.2) sphereEdges.push([i, i + offset + 1]);
      });
    });
    const sphereShape = { vertices: sphereVertices, edges: sphereEdges };
    const orbitShape = (plane, radius) => {
      const vertices = Array.from({ length: 49 }, (_, i) => {
        const angle = (i / 48) * Math.PI * 2;
        const a = Math.cos(angle) * radius;
        const b = Math.sin(angle) * radius;
        return plane === 'xy' ? [a, b, 0] : [a, 0, b];
      });
      return {
        vertices,
        edges: Array.from({ length: 48 }, (_, i) => [i, i + 1]),
      };
    };
    const orbitXY = orbitShape('xy', 1.65);
    const orbitXZ = orbitShape('xz', 1.65);
    const makeCylinder = (centerY, radius, height, segments) => {
      const vertices = [];
      for (const y of [centerY - height / 2, centerY + height / 2]) {
        for (let i = 0; i < segments; i++) {
          const angle = (i / segments) * Math.PI * 2;
          vertices.push([Math.cos(angle) * radius, y, Math.sin(angle) * radius]);
        }
      }
      const edges = [];
      for (let i = 0; i < segments; i++) {
        edges.push([i, (i + 1) % segments], [i + segments, ((i + 1) % segments) + segments]);
      }
      [0, Math.floor(segments / 4), Math.floor(segments / 2), Math.floor(segments * 3 / 4)]
        .forEach((i) => edges.push([i, i + segments]));
      return { vertices, edges };
    };
    const sqlShapes = [-0.5, 0, 0.5].map((centerY) => {
      return makeCylinder(centerY, 0.95, 0.38, 12);
    });
    const sqlBands = [-0.5, 0, 0.5].map((centerY) => {
      const circle = orbitShape('xz', 0.96);
      return {
        vertices: circle.vertices.map(([x, , z]) => [x, centerY, z]),
        edges: circle.edges,
      };
    });
    const osShapes = [
      makeBox(-0.59, 1.075, 0.13, 0.675),
      makeBox(0, 0.925, 0.11, 0.58),
      makeBox(0.55, 0.75, 0.09, 0.47),
    ];
    const osCenterY = (
      Math.min(...osShapes.flatMap((shape) => shape.vertices.map((vertex) => vertex[1])))
      + Math.max(...osShapes.flatMap((shape) => shape.vertices.map((vertex) => vertex[1])))
    ) / 2;
    osShapes.forEach((shape) => {
      shape.vertices = shape.vertices.map(([x, y, z]) => [x, y - osCenterY, z]);
    });
    const sqlOrbit = orbitShape('xz', 1.22);
    const osOrbit = orbitShape('xz', 1.28);
    const sqlAccessoriesRadius = 1.38;
    const osAccessoriesRadius = 1.48;
    const sqlCube = makeBox(0, 0.11, 0.11, 0.11);
    const sqlSatelliteCylinder = makeCylinder(0, 0.13, 0.28, 10);
    const osCube = makeBox(0, 0.11, 0.11, 0.11);
    const osSatelliteCylinder = makeCylinder(0, 0.13, 0.28, 10);

    const fitModelScale = (shapes, orbitRadius, cubeShape, cylinderShape) => {
      const vertices = shapes.flatMap((shape) => shape.vertices);
      for (let i = 0; i < 16; i++) {
        const angle = (i / 16) * Math.PI * 2;
        const centerX = Math.cos(angle) * orbitRadius;
        const centerZ = Math.sin(angle) * orbitRadius;
        [[cubeShape, 0.12], [cylinderShape, -0.12]].forEach(([shape, centerY]) => {
          shape.vertices.forEach(([x, y, z]) => {
            vertices.push([centerX + x, y + centerY, centerZ + z]);
          });
        });
      }
      const ax = Math.PI / 8;
      const ay = -0.35;
      const projectedBounds = vertices.map(([x, y, z]) => {
        const x1 = x * Math.cos(ay) - z * Math.sin(ay);
        const z1 = x * Math.sin(ay) + z * Math.cos(ay);
        const y2 = y * Math.cos(ax) - z1 * Math.sin(ax);
        const z2 = y * Math.sin(ax) + z1 * Math.cos(ax);
        const perspective = 3.6 / (3.6 + z2);
        return [x1 * perspective, y2 * perspective];
      });
      const sizeX = Math.max(...projectedBounds.map(([x]) => x)) - Math.min(...projectedBounds.map(([x]) => x));
      const sizeY = Math.max(...projectedBounds.map(([, y]) => y)) - Math.min(...projectedBounds.map(([, y]) => y));
      return Math.min((h * 0.63) / sizeY, (w * 0.94) / sizeX);
    };

    let w = 400;
    let h = 340;
    let sqlScale = 1;
    let osScale = 1;
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = Math.max(container.clientWidth, 1);
      h = Math.max(container.clientHeight, 1);
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      sqlScale = fitModelScale(
        [...sqlShapes, ...sqlBands, sqlOrbit],
        sqlAccessoriesRadius,
        sqlCube,
        sqlSatelliteCylinder,
      );
      osScale = fitModelScale([...osShapes, osOrbit], osAccessoriesRadius, osCube, osSatelliteCylinder) * 1.185;
    };
    resize();
    if ('ResizeObserver' in window) {
      new ResizeObserver(resize).observe(container);
    }

    let t = 0;
    let lastFrameTime = null;
    let sqlStartedAt = 0;
    let osStartedAt = 0;
    const modeOpacity = { shield: 1, sql: 0, os: 0 };
    let opacityTransition = null;

    const setMode = (modeKey) => {
      const target = { shield: 0, sql: 0, os: 0 };
      target[modeKey] = 1;
      if (modeKey === 'sql') sqlStartedAt = t;
      if (modeKey === 'os') osStartedAt = t;
      if (ctx.prefersReduced) {
        Object.keys(modeOpacity).forEach((key) => { modeOpacity[key] = target[key]; });
        opacityTransition = null;
        draw(performance.now());
      } else {
        opacityTransition = { from: { ...modeOpacity }, to: target, elapsed: 0 };
      }
    };
    ctx.onRegisterModeSetter(setMode);

    const drawWireframe = (shape, ax, ay, scale, color, alpha, nodes, offset = [0, 0, 0]) => {
      if (!alpha) return;
      const projected = shape.vertices.map(([x, y, z]) => {
        x += offset[0];
        y += offset[1];
        z += offset[2];
        const x1 = x * Math.cos(ay) - z * Math.sin(ay);
        const z1 = x * Math.sin(ay) + z * Math.cos(ay);
        const y2 = y * Math.cos(ax) - z1 * Math.sin(ax);
        const z2 = y * Math.sin(ax) + z1 * Math.cos(ax);
        const perspective = 3.6 / (3.6 + z2);
        return [w / 2 + x1 * scale * perspective, h / 2 + y2 * scale * perspective];
      });

      g.globalAlpha = alpha;
      g.strokeStyle = color;
      g.lineWidth = 2;
      g.beginPath();
      shape.edges.forEach(([a, b]) => {
        g.moveTo(projected[a][0], projected[a][1]);
        g.lineTo(projected[b][0], projected[b][1]);
      });
      g.stroke();

      if (nodes) {
        g.fillStyle = '#FFFFFF';
        projected.forEach(([x, y]) => {
          g.beginPath();
          g.arc(x, y, 3.5, 0, Math.PI * 2);
          g.fill();
        });
      }
      g.globalAlpha = 1;
    };

    const drawPoint = (point, ax, ay, scale, alpha) => {
      if (!alpha) return;
      const [x, y, z] = point;
      const x1 = x * Math.cos(ay) - z * Math.sin(ay);
      const z1 = x * Math.sin(ay) + z * Math.cos(ay);
      const y2 = y * Math.cos(ax) - z1 * Math.sin(ax);
      const z2 = y * Math.sin(ax) + z1 * Math.cos(ax);
      const perspective = 3.6 / (3.6 + z2);
      g.globalAlpha = alpha;
      g.fillStyle = '#FFFFFF';
      g.beginPath();
      g.arc(w / 2 + x1 * scale * perspective, h / 2 + y2 * scale * perspective, 3.5, 0, Math.PI * 2);
      g.fill();
      g.globalAlpha = 1;
    };

    const draw = (now) => {
      if (!ctx.prefersReduced) requestAnimationFrame(draw);
      const dt = lastFrameTime === null ? 0.016 : Math.min((now - lastFrameTime) / 1000, 0.05);
      lastFrameTime = now;
      if (!ctx.getVisible()) return;
      if (!ctx.prefersReduced) t += dt;
      g.clearRect(0, 0, w, h);
      const scale = Math.min(w, h) * 0.24;
      const target = ctx.getTargetRot();
      const ax = t * 0.5 + target.x;
      const ay = t * 0.7 + target.y;

      if (opacityTransition) {
        opacityTransition.elapsed += dt;
        const progress = Math.min(opacityTransition.elapsed / 0.3, 1);
        const eased = progress * progress * (3 - 2 * progress);
        Object.keys(modeOpacity).forEach((key) => {
          modeOpacity[key] = opacityTransition.from[key]
            + (opacityTransition.to[key] - opacityTransition.from[key]) * eased;
        });
        if (progress === 1) opacityTransition = null;
      }

      const shieldOpacity = modeOpacity.shield;
      drawWireframe(sphereShape, ax, ay, scale * 1.28, '#0B4FD8', shieldOpacity, true);
      drawWireframe(sphereShape, ax, ay, scale * 1.55, '#5EEAD4', shieldOpacity * 0.35, false);
      drawWireframe(orbitXY, ax, ay, scale, '#2DD4BF', shieldOpacity * 0.65, false);
      drawWireframe(orbitXZ, ax + 0.9, ay, scale, '#60A5FA', shieldOpacity * 0.5, false);
      for (let i = 0; i < 4; i++) {
        const angle = t * (0.48 + i * 0.11) + i * (Math.PI / 2);
        drawPoint([
          Math.cos(angle) * 1.75,
          (i - 1.5) * 0.18 + Math.sin(t * 1.6 + i) * 0.12,
          Math.sin(angle) * 1.75,
        ], ax, ay, scale, shieldOpacity);
      }

      const modelTilt = Math.PI / 8 - 0.18;
      const sqlAx = modelTilt + target.x;
      const sqlElapsed = t - sqlStartedAt;
      const sqlAy = ay + sqlElapsed * 0.18;
      sqlShapes.forEach((shape, index) => {
        drawWireframe(shape, sqlAx, sqlAy, sqlScale, '#93C5FD', modeOpacity.sql * 0.3, false);
        drawWireframe(
          shape,
          sqlAx,
          sqlAy,
          sqlScale,
          index === 2 ? '#60A5FA' : '#0B4FD8',
          modeOpacity.sql * 0.9,
          false,
        );
      });
      sqlBands.forEach((band) => drawWireframe(band, sqlAx, sqlAy, sqlScale, '#93C5FD', modeOpacity.sql * 0.75, false));
      drawWireframe(sqlOrbit, sqlAx, sqlAy, sqlScale, '#93C5FD', modeOpacity.sql * 0.42, false);
      const sqlAngle = sqlElapsed * 0.48;
      drawWireframe(
        sqlCube,
        sqlAx,
        sqlAy,
        sqlScale,
        '#2DD4BF',
        modeOpacity.sql,
        false,
        [Math.cos(sqlAngle) * sqlAccessoriesRadius, 0.12, Math.sin(sqlAngle) * sqlAccessoriesRadius],
      );
      drawWireframe(
        sqlSatelliteCylinder,
        sqlAx,
        sqlAy,
        sqlScale,
        '#F59E0B',
        modeOpacity.sql,
        false,
        [Math.cos(sqlAngle + Math.PI) * sqlAccessoriesRadius, -0.12, Math.sin(sqlAngle + Math.PI) * sqlAccessoriesRadius],
      );

      const osAx = modelTilt + target.x;
      const osElapsed = t - osStartedAt;
      const osAy = ay - osElapsed * 0.16;
      osShapes.forEach((shape) => {
        drawWireframe(shape, osAx, osAy, osScale, '#93C5FD', modeOpacity.os * 0.3, false);
        drawWireframe(shape, osAx, osAy, osScale, '#0B4FD8', modeOpacity.os * 0.9, false);
      });
      drawWireframe(osOrbit, osAx, osAy, osScale, '#93C5FD', modeOpacity.os * 0.42, false);
      const osAngle = osElapsed * 0.48 + 0.7;
      drawWireframe(
        osCube,
        osAx,
        osAy,
        osScale,
        '#2DD4BF',
        modeOpacity.os,
        false,
        [Math.cos(osAngle) * osAccessoriesRadius, 0.12, Math.sin(osAngle) * osAccessoriesRadius],
      );
      drawWireframe(
        osSatelliteCylinder,
        osAx,
        osAy,
        osScale,
        '#F59E0B',
        modeOpacity.os,
        false,
        [Math.cos(osAngle + Math.PI) * osAccessoriesRadius, -0.12, Math.sin(osAngle + Math.PI) * osAccessoriesRadius],
      );
    };
    draw(performance.now());
  }

  document.addEventListener('DOMContentLoaded', initLanding3D);
})();
